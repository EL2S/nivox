from datetime import timedelta
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import Project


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
