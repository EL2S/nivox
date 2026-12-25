from math import ceil

from django.db import models
from django.utils import timezone

from apps.core.models import unique_slug


class Article(models.Model):
    class Category(models.TextChoices):
        NEWS = "news", "Actualité NIVOX"
        ADVICE = "advice", "Conseil & expertise"
        DIGITAL = "digital", "Culture numérique"

    title = models.CharField("titre", max_length=180)
    slug = models.SlugField("adresse de l’article", max_length=240, unique=True, blank=True)
    category = models.CharField("rubrique", max_length=20, choices=Category.choices, default=Category.NEWS)
    excerpt = models.CharField("résumé", max_length=320)
    body = models.TextField("contenu")
    cover = models.ImageField("image de couverture", upload_to="actualites/%Y/%m/", blank=True)
    cover_alt = models.CharField("description de l’image", max_length=240, blank=True)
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

    @property
    def reading_minutes(self):
        """Estimate reading time from the stored article text at 220 wpm."""
        word_count = len(self.body.split())
        return max(1, ceil(word_count / 220))
