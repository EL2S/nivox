from math import ceil
import re
from urllib.parse import parse_qs, urlsplit

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.core.models import unique_slug


class Article(models.Model):
    class MediaType(models.TextChoices):
        IMAGE = "image", "Article avec image"
        VIDEO = "video", "Vidéo"

    class Category(models.TextChoices):
        NEWS = "news", "Actualité NIVOX"
        ADVICE = "advice", "Conseil & expertise"
        DIGITAL = "digital", "Culture numérique"

    title = models.CharField("titre", max_length=180)
    slug = models.SlugField("adresse de l’article", max_length=240, unique=True, blank=True)
    category = models.CharField("rubrique", max_length=20, choices=Category.choices, default=Category.NEWS)
    excerpt = models.CharField("résumé", max_length=320)
    body = models.TextField("contenu")
    media_type = models.CharField("format du média", max_length=12, choices=MediaType.choices, default=MediaType.IMAGE)
    cover = models.ImageField("image de couverture", upload_to="actualites/%Y/%m/", blank=True)
    cover_alt = models.CharField("description de l’image", max_length=240, blank=True)
    video_file = models.FileField("fichier vidéo", upload_to="actualites/videos/%Y/%m/", blank=True)
    video_url = models.URLField("lien vidéo YouTube ou Vimeo", max_length=500, blank=True)
    is_featured = models.BooleanField("mettre en avant", default=False)
    is_published = models.BooleanField("publié", default=False)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    published_at = models.DateTimeField("publié le", null=True, blank=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        ordering = ["-is_featured", "-published_at", "-created_at"]
        indexes = [models.Index(fields=["is_published", "published_at"], name="article_pub_date_idx")]
        verbose_name = "article d’actualité"
        verbose_name_plural = "articles d’actualité"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        if self.is_published and self.published_at is None:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        errors = {}
        video_file = self.video_file
        video_url = (self.video_url or "").strip()

        if self.media_type == self.MediaType.VIDEO:
            if bool(video_file) == bool(video_url):
                errors["video_file"] = "Pour une vidéo, ajoutez un fichier MP4/WebM ou un lien YouTube/Vimeo."
            if video_file:
                filename = getattr(video_file, "name", "").lower()
                if not filename.endswith((".mp4", ".webm")):
                    errors["video_file"] = "Formats acceptés : MP4 et WebM."
                elif getattr(video_file, "size", 0) > 100 * 1024 * 1024:
                    errors["video_file"] = "La vidéo ne doit pas dépasser 100 Mo."
                else:
                    try:
                        file_obj = getattr(video_file, "file", video_file)
                        position = file_obj.tell()
                        file_obj.seek(0)
                        signature = file_obj.read(16)
                        file_obj.seek(position)
                        valid_mp4 = filename.endswith(".mp4") and signature[4:8] == b"ftyp"
                        valid_webm = filename.endswith(".webm") and signature.startswith(b"\x1a\x45\xdf\xa3")
                        if not (valid_mp4 or valid_webm):
                            errors["video_file"] = "Le contenu du fichier ne correspond pas à une vidéo MP4 ou WebM valide."
                    except (AttributeError, OSError, ValueError):
                        errors["video_file"] = "Le fichier vidéo ne peut pas être lu."
            if video_url:
                parsed = urlsplit(video_url)
                host = (parsed.hostname or "").lower().removeprefix("www.")
                if parsed.scheme != "https" or not (
                    host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com")
                    or host == "vimeo.com" or host.endswith(".vimeo.com")
                ):
                    errors["video_url"] = "Utilisez une adresse HTTPS valide de YouTube ou Vimeo."
        elif video_file or video_url:
            errors["video_file"] = "Retirez le fichier et le lien vidéo pour un article avec image."

        if errors:
            raise ValidationError(errors)

    @property
    def video_embed_url(self):
        if not self.video_url:
            return ""
        parsed = urlsplit(self.video_url)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        parts = [part for part in parsed.path.split("/") if part]
        if host == "youtu.be":
            video_id = parts[0] if parts else ""
        elif host == "youtube.com" or host.endswith(".youtube.com"):
            video_id = parse_qs(parsed.query).get("v", [""])[0]
            if not video_id and parts and parts[0] in {"embed", "shorts", "live"}:
                video_id = parts[1] if len(parts) > 1 else ""
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id or ""):
                return f"https://www.youtube-nocookie.com/embed/{video_id}"
            return ""
        elif host == "vimeo.com" or host.endswith(".vimeo.com"):
            video_id = next((part for part in reversed(parts) if part.isdigit()), "")
            return f"https://player.vimeo.com/video/{video_id}" if video_id else ""
        else:
            return ""
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id or ""):
            return f"https://www.youtube-nocookie.com/embed/{video_id}"
        return ""

    @property
    def reading_minutes(self):
        """Estimate reading time from the stored article text at 220 wpm."""
        word_count = len(self.body.split())
        return max(1, ceil(word_count / 220))
