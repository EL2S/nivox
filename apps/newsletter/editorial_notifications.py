"""Queue first-publication newsletter campaigns and dispatch after commit."""

import logging
from urllib.parse import urljoin, urlsplit

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.staticfiles.storage import staticfiles_storage
from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.urls import reverse
from django.utils import timezone

from .models import EditorialCampaign


logger = logging.getLogger(__name__)


def _dispatch_campaign_after_commit(campaign_id, using):
    from .editorial_delivery import dispatch_editorial_campaign

    try:
        dispatch_editorial_campaign(campaign_id, using=using)
    except Exception:
        logger.exception("Échec du traitement immédiat de la campagne newsletter #%s", campaign_id)
        EditorialCampaign.objects.using(using).filter(pk=campaign_id).update(
            status=EditorialCampaign.Status.FAILED,
            finished_at=timezone.now(),
            last_error="Erreur inattendue pendant le traitement immédiat. Consultez les journaux Django.",
        )


def _site_url(path):
    base = getattr(settings, "PUBLIC_SITE_URL", "https://nivoxsarl.pythonanywhere.com").strip()
    if not base:
        base = "https://nivoxsarl.pythonanywhere.com"
    parsed_base = urlsplit(base)
    if parsed_base.scheme != "https" or not parsed_base.netloc:
        raise ValueError("PUBLIC_SITE_URL doit être une adresse HTTPS absolue.")
    return urljoin(base.rstrip("/") + "/", path.lstrip("/"))


def _file_url(field_file):
    if not field_file:
        return ""
    try:
        value = field_file.url
        if value.startswith("https://"):
            return value
        if value.startswith("http://"):
            return ""
        return _site_url(value)
    except (ValueError, OSError):
        logger.exception("Impossible de construire l’URL d’un média pour une notification newsletter.")
        return ""


def _company_sector_is_public(company, using):
    from apps.network.models import Sector

    return bool(company.sector_id) and Sector.objects.using(using).filter(
        pk=company.sector_id, is_active=True
    ).exists()


def _is_public(instance, using):
    if not getattr(instance, "is_published", False):
        return False
    if hasattr(instance, "is_archived") and instance.is_archived:
        return False
    if hasattr(instance, "sector_id") and not _company_sector_is_public(instance, using):
        return False
    return True


def remember_previous_publication(sender, instance, using, **kwargs):
    instance._newsletter_was_public = False
    if not instance.pk:
        return
    available_fields = {field.name for field in sender._meta.concrete_fields}
    state_fields = [name for name in ("is_published", "is_archived", "sector_id") if name in available_fields]
    values = sender._base_manager.using(using).filter(pk=instance.pk).values(*state_fields).first()
    if not values or not values["is_published"]:
        return
    if values.get("is_archived"):
        return
    if values.get("sector_id"):
        from apps.network.models import Sector
        if not Sector.objects.using(using).filter(pk=values["sector_id"], is_active=True).exists():
            return
    instance._newsletter_was_public = True


def _campaign_snapshot(instance, using):
    from apps.actualites.models import Article
    from apps.network.models import Company
    from apps.portfolio.models import Project

    if isinstance(instance, Article):
        return {
            "content_kind": "Actualité",
            "content_title": instance.title,
            "summary": instance.excerpt,
            "public_url": _site_url(reverse("actualites:detail", kwargs={"slug": instance.slug})),
            "cover_url": _file_url(instance.cover),
            "available_at": instance.published_at or timezone.now(),
        }
    if isinstance(instance, Project):
        return {
            "content_kind": "Réalisation",
            "content_title": instance.title,
            "summary": instance.excerpt,
            "public_url": _site_url(reverse("portfolio:detail", kwargs={"slug": instance.slug})),
            "cover_url": _file_url(instance.cover),
            "available_at": instance.published_at or timezone.now(),
        }
    if isinstance(instance, Company):
        return {
            "content_kind": "Entreprise du réseau",
            "content_title": instance.name,
            "summary": instance.summary,
            "public_url": _site_url(reverse("network:company_detail", kwargs={"slug": instance.slug})),
            "cover_url": _file_url(instance.cover) or _file_url(instance.logo),
            "available_at": instance.published_at or timezone.now(),
        }
    raise TypeError(f"Type de contenu éditorial non pris en charge : {instance.__class__.__name__}")


def queue_publication_notification(sender, instance, using, created, **kwargs):
    was_public = getattr(instance, "_newsletter_was_public", False)
    content_type = ContentType.objects.db_manager(using).get_for_model(instance, for_concrete_model=False)
    if was_public:
        campaign = EditorialCampaign.objects.using(using).filter(content_type=content_type, object_id=instance.pk).first()
        if campaign and campaign.status == EditorialCampaign.Status.QUEUED:
            if _is_public(instance, using):
                snapshot = _campaign_snapshot(instance, using)
                for field, value in snapshot.items():
                    setattr(campaign, field, value)
                campaign.save(update_fields=tuple(snapshot))
            else:
                campaign.status = EditorialCampaign.Status.CANCELLED
                campaign.finished_at = timezone.now()
                campaign.last_error = "La publication a été retirée avant l’envoi de la newsletter."
                campaign.save(update_fields=("status", "finished_at", "last_error"))
        return
    if not _is_public(instance, using):
        return
    snapshot = _campaign_snapshot(instance, using)
    campaign, created_campaign = EditorialCampaign.objects.using(using).get_or_create(
        content_type=content_type,
        object_id=instance.pk,
        defaults=snapshot,
    )
    if created_campaign and campaign.available_at <= timezone.now():
        transaction.on_commit(
            lambda campaign_id=campaign.pk, database=using: _dispatch_campaign_after_commit(campaign_id, database),
            using=using,
        )


def cancel_queued_campaign_on_delete(sender, instance, using, **kwargs):
    content_type = ContentType.objects.db_manager(using).get_for_model(instance, for_concrete_model=False)
    EditorialCampaign.objects.using(using).filter(
        content_type=content_type,
        object_id=instance.pk,
        status=EditorialCampaign.Status.QUEUED,
    ).update(
        status=EditorialCampaign.Status.CANCELLED,
        finished_at=timezone.now(),
        last_error="La publication a été supprimée avant l’envoi de la newsletter.",
    )


def remember_sector_state(sender, instance, using, **kwargs):
    instance._newsletter_sector_was_active = sender._base_manager.using(using).filter(pk=instance.pk).values_list("is_active", flat=True).first() if instance.pk else None


def queue_companies_after_sector_change(sender, instance, using, **kwargs):
    was_active = getattr(instance, "_newsletter_sector_was_active", None)
    if was_active is None or was_active == instance.is_active:
        return
    from apps.network.models import Company

    companies = Company.objects.using(using).filter(sector_id=instance.pk, is_published=True, is_archived=False)
    if not instance.is_active:
        content_type = ContentType.objects.db_manager(using).get_for_model(Company, for_concrete_model=False)
        object_ids = companies.values_list("pk", flat=True)
        EditorialCampaign.objects.using(using).filter(
            content_type=content_type,
            object_id__in=object_ids,
            status=EditorialCampaign.Status.QUEUED,
        ).update(
            status=EditorialCampaign.Status.CANCELLED,
            finished_at=timezone.now(),
            last_error="Le secteur a été désactivé avant l’envoi de la newsletter.",
        )
        return
    for company in companies.iterator(chunk_size=200):
        content_type = ContentType.objects.db_manager(using).get_for_model(company, for_concrete_model=False)
        campaign, created_campaign = EditorialCampaign.objects.using(using).get_or_create(
            content_type=content_type,
            object_id=company.pk,
            defaults=_campaign_snapshot(company, using),
        )
        if created_campaign and campaign.available_at <= timezone.now():
            transaction.on_commit(
                lambda campaign_id=campaign.pk, database=using: _dispatch_campaign_after_commit(campaign_id, database),
                using=using,
            )


def connect_editorial_publication_signals():
    from apps.actualites.models import Article
    from apps.network.models import Company
    from apps.network.models import Sector
    from apps.portfolio.models import Project

    for model in (Article, Project, Company):
        label = model._meta.label_lower
        pre_save.connect(
            remember_previous_publication,
            sender=model,
            dispatch_uid=f"nivox.newsletter.previous_publication.{label}",
            weak=False,
        )
        post_save.connect(
            queue_publication_notification,
            sender=model,
            dispatch_uid=f"nivox.newsletter.queue_publication.{label}",
            weak=False,
        )
        post_delete.connect(
            cancel_queued_campaign_on_delete,
            sender=model,
            dispatch_uid=f"nivox.newsletter.cancel_deleted_publication.{label}",
            weak=False,
        )
    pre_save.connect(remember_sector_state, sender=Sector, dispatch_uid="nivox.newsletter.previous_sector_state", weak=False)
    post_save.connect(queue_companies_after_sector_change, sender=Sector, dispatch_uid="nivox.newsletter.sector_publication_change", weak=False)


connect_editorial_publication_signals()
