import re
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db import transaction
from django.db.models import Max
from django.db.models import QuerySet
from django.utils.text import slugify
from django.utils import timezone


class ProjectQuerySet(QuerySet):
    def delete(self):
        using = self.db
        with transaction.atomic(using=using):
            manager = self.model._base_manager.using(using)
            list(manager.select_for_update().values_list("pk", flat=True))
            remaining = list(manager.exclude(pk__in=self.values("pk")).order_by("display_order", "pk").values_list("pk", flat=True))
            result = super().delete()
            Project._normalize_order(manager, remaining)
            return result


class Project(models.Model):
    class MediaType(models.TextChoices):
        IMAGE = "image", "Affiche / flyer"
        VIDEO = "video", "Vidéo"

    class Category(models.TextChoices):
        WEB = "web", "Web & plateformes"
        IDENTITY = "identity", "Identité & design"
        COMMUNICATION = "communication", "Communication digitale"
        INFRASTRUCTURE = "infrastructure", "Infrastructure & sécurité"
        DATA = "data", "IA, data & automatisation"
        OTHER = "other", "Autre projet"

    title = models.CharField("titre du projet", max_length=180)
    slug = models.SlugField("adresse de la page", max_length=240, unique=True, blank=True)
    slug_customized = models.BooleanField(default=False, editable=False)
    client_name = models.CharField("client ou organisation", max_length=160, blank=True)
    category = models.CharField("catégorie", max_length=24, choices=Category.choices, default=Category.OTHER)
    expertise = models.CharField("expertises (séparées par des virgules)", max_length=240, blank=True)
    excerpt = models.CharField("résumé", max_length=320)
    description = models.TextField("description du projet")
    cover = models.ImageField("image de couverture", upload_to="realisations/%Y/%m/")
    cover_alt = models.CharField("description de l’image", max_length=240)
    media_type = models.CharField("format de la réalisation", max_length=12, choices=MediaType.choices, default=MediaType.IMAGE)
    video_file = models.FileField("fichier vidéo", upload_to="realisations/videos/%Y/%m/", blank=True)
    video_url = models.URLField("lien vidéo YouTube ou Vimeo", max_length=500, blank=True)
    display_order = models.PositiveSmallIntegerField("ordre dans la vitrine", default=0, help_text="Les valeurs les plus basses apparaissent en premier.")
    project_url = models.URLField("lien du projet", max_length=500, blank=True)
    is_featured = models.BooleanField("mettre en avant", default=False)
    is_published = models.BooleanField("publié", default=False)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    published_at = models.DateTimeField("publié le", null=True, blank=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)
    objects = ProjectQuerySet.as_manager()

    class Meta:
        ordering = ["-is_featured", "-published_at", "-created_at"]
        indexes = [models.Index(fields=["is_published", "published_at"], name="project_pub_date_idx")]
        verbose_name = "réalisation"
        verbose_name_plural = "réalisations"

    def save(self, *args, **kwargs):
        using = kwargs.get("using") or self._state.db or "default"
        requested_order = self.display_order
        update_fields = kwargs.get("update_fields")
        order_requested = update_fields is None or "display_order" in update_fields
        with transaction.atomic(using=using):
            manager = type(self)._base_manager.using(using)
            # Lock the current sequence before reading the next position. This keeps
            # concurrent portfolio writes from choosing the same order on MySQL.
            list(manager.select_for_update().values_list("pk", flat=True))
            existing = manager.select_for_update().filter(pk=self.pk).first() if self.pk else None
            if existing:
                title_changed = existing.title != self.title and (update_fields is None or "title" in update_fields)
                slug_changed = existing.slug != self.slug
                form_choice = getattr(self, "_slug_customized_by_form", None)
                if form_choice is not None:
                    self.slug_customized = form_choice
                elif slug_changed and not title_changed:
                    self.slug_customized = True
                elif title_changed and not existing.slug_customized:
                    self.slug_customized = False
                else:
                    self.slug_customized = existing.slug_customized
            else:
                form_choice = getattr(self, "_slug_customized_by_form", None)
                self.slug_customized = bool(self.slug) if form_choice is None else form_choice

            if existing and not title_changed and not slug_changed:
                slug_source = self.slug
            else:
                slug_source = self.slug if self.slug_customized and self.slug else self.title
            self.slug = self._make_unique_slug(slug_source, using)
            if self.is_published and self.published_at is None:
                self.published_at = timezone.now()

            if update_fields is not None:
                update_fields = set(update_fields)
                update_fields.update(("slug", "slug_customized"))
                if self.published_at and "is_published" in update_fields:
                    update_fields.add("published_at")
                kwargs["update_fields"] = update_fields

            if existing is None:
                current_max = manager.aggregate(value=Max("display_order"))["value"] or 0
                self.display_order = current_max + 1
                if update_fields is not None:
                    update_fields.add("display_order")
                super().save(*args, **kwargs)
                self._normalize_order(manager, [*manager.exclude(pk=self.pk).order_by("display_order", "pk").values_list("pk", flat=True), self.pk])
                return

            super().save(*args, **kwargs)
            if order_requested and requested_order != existing.display_order:
                ordered_ids = list(manager.exclude(pk=self.pk).order_by("display_order", "pk").values_list("pk", flat=True))
                position = max(1, min(int(requested_order or 1), len(ordered_ids) + 1))
                ordered_ids.insert(position - 1, self.pk)
                self._normalize_order(manager, ordered_ids)
            else:
                self.display_order = existing.display_order

    @staticmethod
    def _normalize_order(manager, ordered_ids):
        for position, project_id in enumerate(ordered_ids, start=1):
            manager.filter(pk=project_id).update(display_order=position)

    def _make_unique_slug(self, source, using):
        base = slugify(source)[:220] or "realisation"
        manager = type(self)._base_manager.using(using)
        suffix = 1
        while True:
            tail = "" if suffix == 1 else f"-{suffix}"
            candidate = f"{base[:240 - len(tail)]}{tail}"
            matches = manager.filter(slug=candidate)
            if self.pk:
                matches = matches.exclude(pk=self.pk)
            if not matches.exists():
                return candidate
            suffix += 1

    def delete(self, *args, **kwargs):
        using = kwargs.get("using") or self._state.db or "default"
        with transaction.atomic(using=using):
            manager = type(self)._base_manager.using(using)
            rows = list(manager.select_for_update().exclude(pk=self.pk).order_by("display_order", "pk").values_list("pk", flat=True))
            result = super().delete(*args, **kwargs)
            self._normalize_order(manager, rows)
            return result

    def clean(self):
        super().clean()
        errors = {}
        video_file = self.video_file
        video_url = (self.video_url or "").strip()

        if self.media_type == self.MediaType.VIDEO:
            if bool(video_file) == bool(video_url):
                errors["video_file"] = "Pour une vidéo, ajoutez un fichier ou un lien, mais pas les deux."
            if video_file:
                filename = getattr(video_file, "name", "").lower()
                if not filename.endswith((".mp4", ".webm")):
                    errors["video_file"] = "Formats acceptés : MP4 et WebM."
                if getattr(video_file, "size", 0) > 100 * 1024 * 1024:
                    errors["video_file"] = "La vidéo ne doit pas dépasser 100 Mo."
                if "video_file" not in errors:
                    try:
                        file_obj = getattr(video_file, "file", video_file)
                        position = file_obj.tell()
                        file_obj.seek(0)
                        signature = file_obj.read(16)
                        file_obj.seek(position)
                        is_mp4 = filename.endswith(".mp4") and signature[4:8] == b"ftyp"
                        is_webm = filename.endswith(".webm") and signature.startswith(b"\x1a\x45\xdf\xa3")
                        if not (is_mp4 or is_webm):
                            errors["video_file"] = "Le contenu du fichier ne correspond pas à une vidéo MP4 ou WebM valide."
                    except (AttributeError, OSError, ValueError):
                        errors["video_file"] = "Le fichier vidéo ne peut pas être lu."
            if video_url:
                parsed = urlsplit(video_url)
                host = (parsed.hostname or "").lower().removeprefix("www.")
                if parsed.scheme != "https" or not (host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com") or host == "vimeo.com" or host.endswith(".vimeo.com")):
                    errors["video_url"] = "Utilisez une adresse HTTPS valide de YouTube ou Vimeo."
        elif video_file or video_url:
            errors["video_file"] = "Retirez le fichier et le lien vidéo pour une affiche ou un flyer."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.title

    @property
    def expertise_items(self):
        """Return clean expertise labels for compact, accessible detail views."""
        return [item.strip() for item in self.expertise.split(",") if item.strip()]

    @property
    def video_embed_url(self):
        """Return a provider embed URL for the validated YouTube/Vimeo link."""
        if not self.video_url:
            return ""
        parsed = urlsplit(self.video_url)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        parts = [part for part in parsed.path.split("/") if part]
        if host == "youtu.be":
            video_id = parts[0] if parts else ""
        elif host == "youtube.com" or host.endswith(".youtube.com"):
            video_id = parse_qs(parsed.query).get("v", [""])[0]
            if not video_id and len(parts) > 1 and parts[0] in {"embed", "shorts", "live"}:
                video_id = parts[1]
            elif not video_id and parts and parts[0] in {"embed", "shorts", "live"}:
                video_id = parts[0]
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id or ""):
                return f"https://www.youtube-nocookie.com/embed/{video_id}"
            return ""
        elif host == "vimeo.com" or host.endswith(".vimeo.com"):
            video_id = next((part for part in reversed(parts) if part.isdigit()), "")
            if video_id:
                return f"https://player.vimeo.com/video/{video_id}"
            return ""
        else:
            return ""
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id or ""):
            return f"https://www.youtube-nocookie.com/embed/{video_id}"
        return ""


class ProjectLike(models.Model):
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="likes",
        verbose_name="réalisation",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="portfolio_likes",
        verbose_name="utilisateur",
    )
    identity_key = models.CharField(
        "identifiant du visiteur",
        max_length=80,
        editable=False,
    )
    created_at = models.DateTimeField("aimé le", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "identity_key"],
                name="uniq_project_like_identity",
            ),
        ]
        indexes = [models.Index(fields=["project", "created_at"], name="project_like_date_idx")]
        verbose_name = "like de réalisation"
        verbose_name_plural = "likes des réalisations"

    def __str__(self):
        return f"Like de {self.project}"
