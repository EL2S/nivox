"""Central, transaction-aware cleanup for uploaded files on model deletion."""

import hashlib
import logging
import os
import ntpath
from pathlib import PurePosixPath

from django.apps import apps
from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.storage import storages
from django.core.files.utils import validate_file_name
from django.db import models, transaction
from django.db.models.signals import post_delete

from .models import MediaDeletionRetry


logger = logging.getLogger(__name__)


def _resolve_storage(storage):
    """Return the configured backend behind Django's lazy default storage."""
    if hasattr(storage, "_wrapped"):
        if storage._wrapped.__class__ is object:
            storage._setup()
        return storage._wrapped
    return storage


def _storage_descriptor(storage):
    storage = _resolve_storage(storage)
    for alias in settings.STORAGES:
        configured_storage = _resolve_storage(storages[alias])
        if _same_storage(configured_storage, storage):
            storage_type = f"{storage.__class__.__module__}.{storage.__class__.__qualname__}"
            key = hashlib.sha256(f"{alias}:{storage_type}".encode("utf-8")).hexdigest()
            return storage, alias, key
    raise ValueError("Le stockage du média n’a pas d’alias Django configuré.")


def _same_storage(left, right):
    left = _resolve_storage(left)
    right = _resolve_storage(right)
    return left is right or left == right


def _validated_storage_name(storage, name):
    if not isinstance(name, str) or not name or "\\" in name or "\x00" in name:
        raise SuspiciousFileOperation("Nom de média invalide.")
    if ntpath.splitdrive(name)[0]:
        raise SuspiciousFileOperation("Un média ne peut pas utiliser un chemin absolu.")
    validate_file_name(name, allow_relative_path=True)
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        raise SuspiciousFileOperation("Le média demandé sort du stockage autorisé.")

    # FileSystemStorage.path() performs Django's safe_join. Resolve symlinks as
    # well so a path inside MEDIA_ROOT cannot escape through a linked directory.
    try:
        root = os.path.realpath(storage.path(""))
        target = os.path.realpath(storage.path(name))
    except (AttributeError, NotImplementedError):
        return name
    if os.path.commonpath((root, target)) != root:
        raise SuspiciousFileOperation("Le média demandé sort du stockage autorisé.")
    return name


def _has_database_reference(storage, file_name, using):
    for model in apps.get_models():
        file_fields = [
            field for field in model._meta.concrete_fields
            if isinstance(field, models.FileField) and _same_storage(field.storage, storage)
        ]
        for field in file_fields:
            if model._base_manager.using(using).filter(**{field.attname: file_name}).exists():
                return True
    return False


def _record_retry(storage, file_name, error, using):
    try:
        _, storage_alias, storage_key = _storage_descriptor(storage)
    except Exception:
        logger.exception("Impossible d’enregistrer la reprise de suppression du média %s", file_name)
        return
    try:
        retry, created = MediaDeletionRetry.objects.using(using).get_or_create(
            storage_key=storage_key,
            file_name=file_name,
            defaults={
                "storage_alias": storage_alias,
                "last_error": str(error)[:4000],
            },
        )
        if not created:
            retry.attempts += 1
            retry.last_error = str(error)[:4000]
            retry.save(using=using, update_fields=("attempts", "last_error", "updated_at"))
    except Exception:
        logger.exception("La reprise de suppression du média %s n’a pas pu être enregistrée", file_name)


def delete_media_if_unused(storage, file_name, *, using="default", retry_id=None):
    """Delete a stored file after checking all surviving FileField references."""
    storage = _resolve_storage(storage)
    retry = MediaDeletionRetry.objects.using(using).filter(pk=retry_id).first() if retry_id else None
    try:
        file_name = _validated_storage_name(storage, file_name)
    except SuspiciousFileOperation as error:
        logger.error("Refus de supprimer un chemin de média non autorisé : %s", file_name)
        if retry:
            retry.last_error = str(error)[:4000]
            retry.save(using=using, update_fields=("last_error", "updated_at"))
        return False
    try:
        if _has_database_reference(storage, file_name, using):
            if retry:
                retry.delete(using=using)
            return False
        if storage.exists(file_name):
            storage.delete(file_name)
        if retry:
            retry.delete(using=using)
        return True
    except Exception as error:
        logger.exception("Échec de la suppression du média %s", file_name)
        if retry:
            retry.attempts += 1
            retry.last_error = str(error)[:4000]
            retry.save(using=using, update_fields=("attempts", "last_error", "updated_at"))
        else:
            _record_retry(storage, file_name, error, using)
        return False


def retry_pending_media_deletions(*, using="default", limit=None):
    queryset = MediaDeletionRetry.objects.using(using).order_by("created_at", "pk")
    if limit:
        queryset = queryset[:limit]
    results = {"deleted": 0, "retained": 0, "failed": 0}
    for pending in queryset:
        try:
            storage = storages[pending.storage_alias]
            before = pending.pk
            deleted = delete_media_if_unused(
                storage, pending.file_name, using=using, retry_id=pending.pk
            )
            if deleted:
                results["deleted"] += 1
            elif not MediaDeletionRetry.objects.using(using).filter(pk=before).exists():
                results["retained"] += 1
            else:
                results["failed"] += 1
        except Exception as error:
            logger.exception("Impossible de reprendre la suppression du média %s", pending.file_name)
            MediaDeletionRetry.objects.using(using).filter(pk=pending.pk).update(
                attempts=models.F("attempts") + 1, last_error=str(error)[:4000]
            )
            results["failed"] += 1
    return results


def schedule_model_file_cleanup(sender, instance, using, **kwargs):
    for field in sender._meta.concrete_fields:
        if not isinstance(field, models.FileField):
            continue
        file_field = getattr(instance, field.attname, None)
        file_name = getattr(file_field, "name", None)
        if not file_name:
            continue
        storage = _resolve_storage(field.storage)
        transaction.on_commit(
            lambda storage=storage, file_name=file_name, using=using: delete_media_if_unused(
                storage, file_name, using=using
            ),
            using=using,
            robust=True,
        )


post_delete.connect(
    schedule_model_file_cleanup,
    dispatch_uid="nivox.central_uploaded_media_cleanup",
    weak=False,
)
