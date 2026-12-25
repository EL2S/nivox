from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Article


class PublicArticleTests(TestCase):
    def create_article(self, title, **overrides):
        values = {
            "excerpt": f"Résumé de {title}.",
            "body": f"Contenu consacré à {title}.",
            "category": Article.Category.NEWS,
            "is_published": True,
            "published_at": timezone.now() - timedelta(minutes=1),
        }
        values.update(overrides)
        return Article.objects.create(title=title, **values)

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

    def test_reading_time_is_based_on_article_text(self):
        short = Article(title="Court", excerpt="Résumé", body="Quelques mots.")
        long = Article(title="Long", excerpt="Résumé", body="mot " * 221)

        self.assertEqual(short.reading_minutes, 1)
        self.assertEqual(long.reading_minutes, 2)

    def test_search_and_category_filters_only_return_matching_published_articles(self):
        matching = self.create_article(
            "Sécurité numérique", category=Article.Category.ADVICE,
        )
        self.create_article("Projet créatif", category=Article.Category.DIGITAL)
        self.create_article("Brouillon sécurité", is_published=False)

        response = self.client.get(
            reverse("actualites:liste"),
            {"q": "sécurité", "category": Article.Category.ADVICE},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, matching.title)
        self.assertEqual(response.context["result_count"], 1)
        self.assertEqual(response.context["current_category"], Article.Category.ADVICE)
        self.assertNotContains(response, "Projet créatif")
        self.assertNotContains(response, "Brouillon sécurité")

    def test_featured_article_is_promoted_once_and_other_articles_link_to_details(self):
        featured = self.create_article("À la une", is_featured=True)
        ordinary = self.create_article("À découvrir")

        response = self.client.get(reverse("actualites:liste"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["featured_article"], featured)
        self.assertContains(response, reverse("actualites:detail", kwargs={"slug": ordinary.slug}))
        self.assertNotIn(featured, response.context["articles"])
        self.assertIn(ordinary, response.context["articles"])
        self.assertEqual(response.context["result_count"], 2)

    def test_invalid_category_is_ignored_without_breaking_the_listing(self):
        article = self.create_article("Article public")

        response = self.client.get(reverse("actualites:liste"), {"category": "unknown"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, article.title)
        self.assertEqual(response.context["current_category"], "")

    def test_detail_shows_reading_metadata_and_related_articles_from_same_category(self):
        article = self.create_article("Article principal", category=Article.Category.ADVICE)
        related = self.create_article("Autre conseil", category=Article.Category.ADVICE)
        self.create_article("Autre rubrique", category=Article.Category.DIGITAL)

        response = self.client.get(
            reverse("actualites:detail", kwargs={"slug": article.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, article.title)
        self.assertContains(response, "1 min de lecture")
        self.assertContains(response, "Accueil")
        self.assertContains(response, "À lire aussi")
        self.assertContains(response, related.title)
        self.assertNotContains(response, "Autre rubrique")

    def test_unpublished_article_detail_returns_not_found(self):
        article = Article.objects.create(
            title="Brouillon", excerpt="Pas public.", body="Contenu interne."
        )

        response = self.client.get(
            reverse("actualites:detail", kwargs={"slug": article.slug})
        )

        self.assertEqual(response.status_code, 404)
