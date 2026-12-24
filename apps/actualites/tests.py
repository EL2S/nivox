from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Article


class PublicArticleTests(TestCase):
    def test_only_published_articles_with_reached_publish_date_are_public(self):
        now = timezone.now()
        visible = Article.objects.create(
            title="Conseils numériques", excerpt="Des repères utiles.",
            body="Quelques conseils pour les projets numériques.",
            is_published=True, published_at=now - timedelta(minutes=1),
        )
        Article.objects.create(
            title="Brouillon", excerpt="Pas encore public.", body="Contenu interne.",
        )
        Article.objects.create(
            title="Programmée", excerpt="À publier plus tard.", body="Contenu programmé.",
            is_published=True, published_at=now + timedelta(days=1),
        )

        response = self.client.get(reverse("actualites:liste"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, visible.title)
        self.assertNotContains(response, "Brouillon")
        self.assertNotContains(response, "Programmée")

    def test_unpublished_article_detail_returns_not_found(self):
        article = Article.objects.create(
            title="Brouillon", excerpt="Pas public.", body="Contenu interne."
        )

        response = self.client.get(
            reverse("actualites:detail", kwargs={"slug": article.slug})
        )

        self.assertEqual(response.status_code, 404)
