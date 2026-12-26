from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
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

    def test_video_articles_accept_a_valid_youtube_link_and_build_a_private_embed(self):
        article = Article(
            title="Vidéo NIVOX", excerpt="Présentation vidéo", body="Contenu",
            media_type=Article.MediaType.VIDEO,
            video_url="https://youtu.be/abcdefghijk",
        )

        article.clean()

        self.assertEqual(article.video_embed_url, "https://www.youtube-nocookie.com/embed/abcdefghijk")

    def test_video_articles_require_one_supported_source_and_validate_upload_signature(self):
        missing_source = Article(title="Vidéo", media_type=Article.MediaType.VIDEO)
        with self.assertRaises(ValidationError) as raised:
            missing_source.clean()
        self.assertIn("video_file", raised.exception.message_dict)

        invalid_file = Article(
            title="Vidéo", media_type=Article.MediaType.VIDEO,
            video_file=SimpleUploadedFile("clip.mp4", b"not a video", content_type="video/mp4"),
        )
        with self.assertRaises(ValidationError) as raised:
            invalid_file.clean()
        self.assertIn("video_file", raised.exception.message_dict)

        invalid_link = Article(
            title="Vidéo", media_type=Article.MediaType.VIDEO,
            video_url="https://youtube.com.attacker.example/video",
        )
        with self.assertRaises(ValidationError) as raised:
            invalid_link.clean()
        self.assertIn("video_url", raised.exception.message_dict)

    def test_video_article_detail_renders_uploaded_video_and_provider_embed(self):
        uploaded = self.create_article(
            "Fichier vidéo", media_type=Article.MediaType.VIDEO,
            video_file="actualites/videos/fichier.mp4",
        )
        response = self.client.get(reverse("actualites:detail", kwargs={"slug": uploaded.slug}))
        self.assertContains(response, "<video", html=False)
        self.assertContains(response, "/media/actualites/videos/fichier.mp4")

        embedded = self.create_article(
            "Vidéo YouTube", media_type=Article.MediaType.VIDEO,
            video_url="https://youtu.be/abcdefghijk",
        )
        response = self.client.get(reverse("actualites:detail", kwargs={"slug": embedded.slug}))
        self.assertContains(response, "<iframe", html=False)
        self.assertContains(response, "https://www.youtube-nocookie.com/embed/abcdefghijk")
        self.assertContains(response, "Vidéo ·")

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

    def test_news_use_six_items_per_server_page_and_keep_filters_in_page_links(self):
        for index in range(13):
            self.create_article(
                f"Edition-13 article {index:02d}",
                category=Article.Category.ADVICE,
            )

        first_page = self.client.get(reverse("actualites:liste"), {
            "q": "Edition-13", "category": Article.Category.ADVICE,
        })
        second_page = self.client.get(reverse("actualites:liste"), {
            "q": "Edition-13", "category": Article.Category.ADVICE, "page": "2",
        })

        self.assertEqual(first_page.context["result_count"], 13)
        self.assertEqual(len(first_page.context["articles"]), 6)
        self.assertEqual(first_page.context["range_start"], 1)
        self.assertEqual(first_page.context["range_end"], 6)
        self.assertContains(first_page, "q=Edition-13&amp;category=advice&amp;page=2")
        self.assertEqual(second_page.context["range_start"], 7)
        self.assertEqual(second_page.context["range_end"], 12)

    def test_news_invalid_page_number_falls_back_to_last_valid_page(self):
        for index in range(14):
            self.create_article(f"Volume-14 article {index:02d}")

        response = self.client.get(reverse("actualites:liste"), {
            "q": "Volume-14", "page": "999",
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].number, 3)
        self.assertEqual(response.context["range_start"], 13)
        self.assertEqual(response.context["range_end"], 14)

    def test_news_pagination_scales_for_small_and_large_collections(self):
        for volume in (3, 9, 30, 101):
            for index in range(volume):
                self.create_article(f"Volume-{volume} article {index:03d}")
            response = self.client.get(
                reverse("actualites:liste"), {"q": f"Volume-{volume}"}
            )
            with self.subTest(volume=volume):
                self.assertEqual(response.context["result_count"], volume)
                self.assertEqual(response.context["page_obj"].paginator.num_pages, (volume + 5) // 6)
                self.assertLessEqual(
                    len(response.context["articles"])
                    + int(response.context["featured_article"] is not None),
                    6,
                )

    def test_unpublished_article_detail_returns_not_found(self):
        article = Article.objects.create(
            title="Brouillon", excerpt="Pas public.", body="Contenu interne."
        )

        response = self.client.get(
            reverse("actualites:detail", kwargs={"slug": article.slug})
        )

        self.assertEqual(response.status_code, 404)
