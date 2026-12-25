from datetime import timedelta
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import Project, ProjectLike


class ProjectSlugAndOrderTests(TestCase):
    def make_project(self, title, **extra):
        return Project.objects.create(
            title=title,
            excerpt="Résumé de projet.",
            description="Présentation du projet.",
            cover="cover.png",
            cover_alt="Visuel de couverture",
            **extra,
        )

    def test_new_projects_get_unique_title_slugs_and_append_order(self):
        first = self.make_project("TPM — Carrelage moderne", display_order=42)
        second = self.make_project("TPM — Carrelage moderne", display_order=1)

        self.assertEqual(first.slug, "tpm-carrelage-moderne")
        self.assertEqual(second.slug, "tpm-carrelage-moderne-2")
        second.excerpt = "Résumé modifié"
        second.save()
        second.refresh_from_db()
        self.assertEqual(second.slug, "tpm-carrelage-moderne-2")
        self.assertEqual(first.display_order, 1)
        self.assertEqual(second.display_order, 2)

    def test_automatic_slug_changes_with_title_but_custom_slug_is_preserved(self):
        automatic = self.make_project("Premier titre")
        automatic.title = "Nouveau titre"
        automatic.save()
        automatic.refresh_from_db()
        self.assertEqual(automatic.slug, "nouveau-titre")

        custom = self.make_project("Titre initial")
        custom.slug = "adresse-choisie"
        custom.save()
        custom.title = "Titre modifié"
        custom.save()
        custom.refresh_from_db()
        self.assertEqual(custom.slug, "adresse-choisie")
        self.assertTrue(custom.slug_customized)

    def test_manual_duplicate_slug_is_resolved_without_integrity_error(self):
        first = self.make_project("Premier projet")
        second = self.make_project("Deuxième projet")
        second.slug = first.slug
        second.save()
        second.refresh_from_db()
        self.assertEqual(second.slug, "premier-projet-2")

    def test_moving_a_project_reorders_every_other_project_contiguously(self):
        first = self.make_project("Projet A")
        second = self.make_project("Projet B")
        third = self.make_project("Projet C")
        third.display_order = 1
        third.save()

        self.assertEqual(list(Project.objects.order_by("display_order").values_list("title", "display_order")), [
            ("Projet C", 1), ("Projet A", 2), ("Projet B", 3),
        ])

    def test_single_and_queryset_deletion_compact_remaining_positions(self):
        projects = [self.make_project(f"Projet {index}") for index in range(5)]
        projects[1].delete()
        Project.objects.filter(pk=projects[3].pk).delete()

        self.assertEqual(list(Project.objects.order_by("display_order").values_list("display_order", flat=True)), [1, 2, 3])


class ProjectMediaValidationTests(SimpleTestCase):
    def test_video_requires_exactly_one_media_source(self):
        project = Project(media_type=Project.MediaType.VIDEO)

        with self.assertRaises(ValidationError) as raised:
            project.clean()

        self.assertIn("video_file", raised.exception.message_dict)

    def test_video_upload_signature_is_checked(self):
        project = Project(
            media_type=Project.MediaType.VIDEO,
            video_file=SimpleUploadedFile(
                "clip.mp4", b"this is not a video", content_type="video/mp4"
            ),
        )

        with self.assertRaises(ValidationError) as raised:
            project.clean()

        self.assertIn("video_file", raised.exception.message_dict)
        self.assertIn("ne correspond pas", raised.exception.message_dict["video_file"][0])

    def test_video_links_reject_non_provider_hosts_and_http(self):
        for url in (
            "https://youtube.com.attacker.example/watch?v=123",
            "http://youtube.com/watch?v=123",
        ):
            project = Project(media_type=Project.MediaType.VIDEO, video_url=url)
            with self.subTest(url=url):
                with self.assertRaises(ValidationError) as raised:
                    project.clean()
                self.assertIn("video_url", raised.exception.message_dict)

    def test_image_project_rejects_attached_video(self):
        project = Project(
            media_type=Project.MediaType.IMAGE,
            video_url="https://youtu.be/12345678901",
        )

        with self.assertRaises(ValidationError) as raised:
            project.clean()

        self.assertIn("video_file", raised.exception.message_dict)


class PublicProjectTests(TestCase):
    def make_cover(self):
        stream = BytesIO()
        Image.new("RGB", (8, 8), "blue").save(stream, format="PNG")
        return SimpleUploadedFile(
            "cover.png", stream.getvalue(), content_type="image/png"
        )

    def create_project(self, title, **kwargs):
        return Project.objects.create(
            title=title,
            excerpt="Une réalisation NIVOX.",
            description="Description publique du projet.",
            cover=self.make_cover(),
            cover_alt="Visuel du projet",
            **kwargs,
        )

    def test_public_list_and_detail_only_show_released_projects(self):
        now = timezone.now()
        visible = self.create_project(
            "Projet publié", is_published=True,
            published_at=now - timedelta(minutes=1),
        )
        self.create_project("Projet brouillon")
        self.create_project(
            "Projet programmé", is_published=True,
            published_at=now + timedelta(days=1),
        )

        listing = self.client.get(reverse("portfolio:liste"))
        detail = self.client.get(
            reverse("portfolio:detail", kwargs={"slug": visible.slug})
        )
        self.assertContains(listing, "Projet publié")
        self.assertNotContains(listing, "Projet brouillon")
        self.assertNotContains(listing, "Projet programmé")
        self.assertEqual(detail.status_code, 200)

        for unavailable in Project.objects.exclude(pk=visible.pk):
            response = self.client.get(
                reverse("portfolio:detail", kwargs={"slug": unavailable.slug})
            )
            self.assertEqual(response.status_code, 404)

    def test_combined_search_category_and_format_filters_return_real_matches(self):
        now = timezone.now()
        target = self.create_project(
            "Campagne sécurité", category=Project.Category.INFRASTRUCTURE,
            media_type=Project.MediaType.VIDEO,
            video_url="https://youtu.be/12345678901", video_file="",
            is_published=True, published_at=now,
        )
        self.create_project(
            "Campagne sécurité affiche", category=Project.Category.INFRASTRUCTURE,
            is_published=True, published_at=now,
        )
        self.create_project(
            "Vidéo autre catégorie", category=Project.Category.WEB,
            media_type=Project.MediaType.VIDEO,
            video_url="https://youtu.be/12345678901", video_file="",
            is_published=True, published_at=now,
        )

        response = self.client.get(reverse("portfolio:liste"), {
            "q": "sécurité", "category": Project.Category.INFRASTRUCTURE,
            "media_type": Project.MediaType.VIDEO,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["result_count"], 1)
        self.assertEqual(list(response.context["projects"]), [target])
        self.assertContains(response, target.title)
        self.assertNotContains(response, "Campagne sécurité affiche")

    def test_project_pagination_ranges_and_invalid_page_fallback(self):
        now = timezone.now()
        for index in range(30):
            Project.objects.create(
                title=f"Dataset-30 projet {index:02d}",
                excerpt="Projet de test.", description="Contenu de test.",
                cover="cover.png", cover_alt="Visuel", category=Project.Category.WEB,
                media_type=Project.MediaType.IMAGE, display_order=index,
                is_published=True, published_at=now,
            )

        first_page = self.client.get(reverse("portfolio:liste"), {"q": "Dataset-30"})
        third_page = self.client.get(
            reverse("portfolio:liste"), {"q": "Dataset-30", "page": "3"}
        )
        invalid_page = self.client.get(
            reverse("portfolio:liste"), {"q": "Dataset-30", "page": "999"}
        )

        self.assertEqual(first_page.context["result_count"], 30)
        self.assertEqual(first_page.context["range_start"], 1)
        self.assertEqual(first_page.context["range_end"], 9)
        self.assertEqual(third_page.context["range_start"], 19)
        self.assertEqual(third_page.context["range_end"], 27)
        self.assertEqual(invalid_page.context["page_obj"].number, 4)
        self.assertContains(first_page, "q=Dataset-30&amp;page=2")

    def test_project_pagination_scales_for_small_and_large_collections(self):
        now = timezone.now()
        for volume in (3, 9, 30, 101):
            for index in range(volume):
                Project.objects.create(
                    title=f"Volume-{volume} projet {index:03d}",
                    excerpt="Projet de test.", description="Contenu de test.",
                    cover="cover.png", cover_alt="Visuel", category=Project.Category.WEB,
                    media_type=Project.MediaType.IMAGE, display_order=index,
                    is_published=True, published_at=now,
                )
            response = self.client.get(
                reverse("portfolio:liste"), {"q": f"Volume-{volume}"}
            )
            with self.subTest(volume=volume):
                self.assertEqual(response.context["result_count"], volume)
                self.assertEqual(response.context["page_obj"].paginator.num_pages, (volume + 8) // 9)
                self.assertEqual(len(response.context["projects"]), min(volume, 9))


class ProjectLikeTests(TestCase):
    def make_cover(self):
        stream = BytesIO()
        Image.new("RGB", (8, 8), "blue").save(stream, format="PNG")
        return SimpleUploadedFile("cover.png", stream.getvalue(), content_type="image/png")

    def create_project(self, title, media_type=Project.MediaType.IMAGE):
        now = timezone.now()
        return Project.objects.create(
            title=title,
            excerpt="Une réalisation NIVOX.",
            description="Description publique du projet.",
            cover=self.make_cover(),
            cover_alt="Visuel du projet",
            media_type=media_type,
            video_url="https://youtu.be/12345678901" if media_type == Project.MediaType.VIDEO else "",
            is_published=True,
            published_at=now,
        )

    def anonymous_client_for(self, project):
        client = Client(enforce_csrf_checks=True)
        page = client.get(reverse("portfolio:detail", kwargs={"slug": project.slug}))
        self.assertEqual(page.status_code, 200)
        csrf_token = client.cookies["csrftoken"].value
        return client, csrf_token

    def send_like(self, client, csrf_token, project, liked, **extra):
        payload = {"liked": str(liked).lower(), **extra}
        return client.post(
            reverse("portfolio:like", kwargs={"slug": project.slug}),
            payload,
            HTTP_ACCEPT="application/json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )

    def test_like_is_persisted_idempotent_removable_and_reflected_after_reload(self):
        project = self.create_project("Affiche NIVOX")
        client, csrf_token = self.anonymous_client_for(project)

        first = self.send_like(client, csrf_token, project, True, count="999999")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json(), {"liked": True, "count": 1})
        self.assertIn("nivox_like_visitor", client.cookies)
        self.assertTrue(client.cookies["nivox_like_visitor"]["httponly"])
        self.assertEqual(ProjectLike.objects.filter(project=project).count(), 1)

        duplicate = self.send_like(client, csrf_token, project, True)
        self.assertEqual(duplicate.json(), {"liked": True, "count": 1})
        self.assertEqual(ProjectLike.objects.filter(project=project).count(), 1)

        refreshed_page = client.get(reverse("portfolio:detail", kwargs={"slug": project.slug}))
        self.assertContains(refreshed_page, 'aria-pressed="true"')
        self.assertContains(refreshed_page, 'data-like-count>1</span>')

        removed = self.send_like(client, csrf_token, project, False)
        self.assertEqual(removed.json(), {"liked": False, "count": 0})
        self.assertFalse(ProjectLike.objects.filter(project=project).exists())

    def test_image_and_video_have_independent_like_counts(self):
        image = self.create_project("Affiche NIVOX")
        video = self.create_project("Vidéo NIVOX", media_type=Project.MediaType.VIDEO)
        client, csrf_token = self.anonymous_client_for(image)

        self.assertEqual(self.send_like(client, csrf_token, image, True).json()["count"], 1)
        self.assertEqual(self.send_like(client, csrf_token, video, True).json()["count"], 1)
        self.assertEqual(image.likes.count(), 1)
        self.assertEqual(video.likes.count(), 1)

        self.assertEqual(self.send_like(client, csrf_token, image, False).json()["count"], 0)
        self.assertEqual(video.likes.count(), 1)

    def test_database_unique_constraint_prevents_duplicate_identity(self):
        project = self.create_project("Affiche NIVOX")
        ProjectLike.objects.create(project=project, identity_key="visitor:stable-id")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProjectLike.objects.create(project=project, identity_key="visitor:stable-id")

    def test_authenticated_user_keeps_one_like_across_sessions(self):
        project = self.create_project("Affiche NIVOX")
        user = get_user_model().objects.create_user(username="portfolio-visitor", password="valid-test-password")
        first_client = Client()
        first_client.force_login(user)
        first = first_client.post(
            reverse("portfolio:like", kwargs={"slug": project.slug}),
            {"liked": "true"},
            HTTP_ACCEPT="application/json",
        )
        second_client = Client()
        second_client.force_login(user)
        second = second_client.post(
            reverse("portfolio:like", kwargs={"slug": project.slug}),
            {"liked": "true"},
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(first.json(), {"liked": True, "count": 1})
        self.assertEqual(second.json(), {"liked": True, "count": 1})
        self.assertEqual(ProjectLike.objects.filter(project=project, user=user).count(), 1)

    def test_anonymous_cookie_is_marked_secure_on_https(self):
        project = self.create_project("Affiche NIVOX")
        client = Client(enforce_csrf_checks=True)
        page = client.get(reverse("portfolio:detail", kwargs={"slug": project.slug}), secure=True)
        self.assertEqual(page.status_code, 200)
        self.assertTrue(page.cookies["nivox_like_visitor"]["secure"])
        csrf_token = client.cookies["csrftoken"].value
        response = self.send_like(client, csrf_token, project, True)
        self.assertEqual(response.status_code, 200)

    def test_content_panel_lists_real_like_counts(self):
        project = self.create_project("Réalisation appréciée")
        second_project = self.create_project("Autre réalisation")
        ProjectLike.objects.create(project=project, identity_key="visitor:admin-check")
        ProjectLike.objects.create(project=project, identity_key="visitor:admin-check-2")
        admin_user = get_user_model().objects.create_superuser(
            username="portfolio-admin",
            email="portfolio-admin@example.com",
            password="valid-admin-test-password",
        )
        client = Client()
        client.force_login(admin_user)
        response = client.get(reverse("portfolio_panel:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Réalisation appréciée")
        self.assertContains(response, "Likes")
        sorted_response = client.get(reverse("portfolio_panel:list") + "?tri=likes")
        content = sorted_response.content.decode()
        self.assertLess(content.index("Réalisation appréciée"), content.index(second_project.title))

    def test_homepage_hero_renders_the_compact_heading_and_real_like_state(self):
        project = self.create_project("Affiche NIVOX")
        ProjectLike.objects.create(project=project, identity_key="visitor:hero-check")
        response = self.client.get(reverse("pages:accueil"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nos réalisations")
        self.assertNotContains(response, "Portfolio NIVOX")
        self.assertContains(response, 'data-showcase-like')
        self.assertContains(response, 'data-like-count>1</span>')

    def test_image_detail_uses_full_image_viewer_and_conditional_project_information(self):
        project = self.create_project("Affiche complète")
        project.expertise = "Design graphique,  Communication visuelle,, "
        project.client_name = "Client NIVOX"
        project.project_url = "https://example.com/projet"
        project.save(update_fields=["expertise", "client_name", "project_url"])

        response = self.client.get(reverse("portfolio:detail", kwargs={"slug": project.slug}))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "data-project-lightbox-open")
        self.assertContains(response, "Visuel original · proportions conservées")
        self.assertContains(response, "Client NIVOX")
        self.assertContains(response, "Design graphique")
        self.assertContains(response, "Communication visuelle")
        self.assertContains(response, "https://example.com/projet")
        self.assertNotContains(response, ",,")

    def test_video_upload_detail_uses_native_html5_controls_and_cover_poster(self):
        project = self.create_project("Vidéo à lire", media_type=Project.MediaType.VIDEO)
        project.video_file = SimpleUploadedFile("clip.mp4", b"fake-video-data", content_type="video/mp4")
        project.save(update_fields=["video_file"])

        response = self.client.get(reverse("portfolio:detail", kwargs={"slug": project.slug}))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<video", html=False)
        self.assertContains(response, "controls", html=False)
        self.assertContains(response, "playsinline", html=False)
        self.assertContains(response, "preload=\"metadata\"", html=False)
        self.assertContains(response, "poster=\"", html=False)
        self.assertNotContains(response, 'data-project-lightbox-open')

    def test_external_video_detail_keeps_cover_until_visitor_requests_play(self):
        project = self.create_project("Vidéo externe", media_type=Project.MediaType.VIDEO)
        project.video_file = ""
        project.video_url = "https://youtu.be/12345678901"
        project.save(update_fields=["video_file", "video_url"])

        response = self.client.get(reverse("portfolio:detail", kwargs={"slug": project.slug}))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "data-project-embed-player")
        self.assertContains(response, "data-project-embed-play")
        self.assertContains(response, "youtube-nocookie.com/embed/12345678901")
        self.assertNotContains(response, "<iframe", html=False)

    def test_invalid_like_state_is_rejected_and_csrf_is_enforced(self):
        project = self.create_project("Affiche NIVOX")
        client, csrf_token = self.anonymous_client_for(project)
        invalid = self.send_like(client, csrf_token, project, "maybe")
        self.assertEqual(invalid.status_code, 400)

        no_csrf_client = Client(enforce_csrf_checks=True)
        rejected = no_csrf_client.post(
            reverse("portfolio:like", kwargs={"slug": project.slug}),
            {"liked": "true"},
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(rejected.status_code, 403)
