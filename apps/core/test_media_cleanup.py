import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.actualites.models import Article
from apps.core.media_cleanup import retry_pending_media_deletions
from apps.core.models import MediaDeletionRetry
from apps.network.models import Company, CompanyMedia, Sector
from apps.portfolio.models import Project


class UploadedMediaCleanupTests(TestCase):
    def create_article_with_cover(self, title, file_name="cover.png"):
        article = Article.objects.create(title=title, excerpt="Résumé", body="Contenu")
        article.cover.save(file_name, ContentFile(b"image data"), save=True)
        return article

    def test_deleting_article_removes_unreferenced_cover_after_commit(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            article = self.create_article_with_cover("Actualité")
            storage, file_name = article.cover.storage, article.cover.name
            self.assertTrue(storage.exists(file_name))

            with self.captureOnCommitCallbacks(execute=True):
                article.delete()

            self.assertFalse(storage.exists(file_name))

    def test_shared_file_is_kept_until_its_last_database_reference_is_deleted(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            first = self.create_article_with_cover("Article un", "shared.png")
            second = Article.objects.create(title="Article deux", excerpt="Résumé", body="Contenu")
            second.cover.name = first.cover.name
            second.save(update_fields=("cover",))
            storage, file_name = first.cover.storage, first.cover.name

            with self.captureOnCommitCallbacks(execute=True):
                first.delete()
            self.assertTrue(storage.exists(file_name))

            with self.captureOnCommitCallbacks(execute=True):
                second.delete()
            self.assertFalse(storage.exists(file_name))

    def test_company_cascade_removes_logo_cover_gallery_image_and_video(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            sector = Sector.objects.create(name="Services")
            company = Company.objects.create(
                name="Atelier NIVOX", sector=sector, summary="Résumé", description="Détail"
            )
            company.logo.save("logo.png", ContentFile(b"logo"), save=True)
            company.cover.save("cover.png", ContentFile(b"cover"), save=True)
            media = CompanyMedia.objects.create(company=company, title="Galerie")
            media.image.save("gallery.png", ContentFile(b"gallery"), save=True)
            media.video_file.save("clip.mp4", ContentFile(b"video"), save=True)
            storage = company.logo.storage
            file_names = (company.logo.name, company.cover.name, media.image.name, media.video_file.name)
            self.assertTrue(all(storage.exists(name) for name in file_names))

            with self.captureOnCommitCallbacks(execute=True):
                company.delete()

            self.assertFalse(CompanyMedia.objects.exists())
            self.assertTrue(all(not storage.exists(name) for name in file_names))

    def test_deleting_project_removes_its_cover_and_video(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            project = Project.objects.create(
                title="Projet NIVOX", excerpt="Résumé", description="Description",
                cover_alt="Couverture",
            )
            project.cover.save("poster.png", ContentFile(b"poster"), save=True)
            project.video_file.save("video.mp4", ContentFile(b"video"), save=True)
            storage = project.cover.storage
            file_names = (project.cover.name, project.video_file.name)

            with self.captureOnCommitCallbacks(execute=True):
                project.delete()

            self.assertTrue(all(not storage.exists(name) for name in file_names))

    def test_storage_failure_is_recorded_and_can_be_retried(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            article = self.create_article_with_cover("À reprendre", "retry.png")
            field_storage = article.cover.storage
            storage = field_storage._wrapped
            file_name = article.cover.name

            with patch.object(storage, "delete", side_effect=OSError("stockage indisponible")):
                with self.captureOnCommitCallbacks(execute=True):
                    article.delete()

            self.assertTrue(storage.exists(file_name))
            self.assertEqual(MediaDeletionRetry.objects.count(), 1)

            results = retry_pending_media_deletions()

            self.assertEqual(results, {"deleted": 1, "retained": 0, "failed": 0})
            self.assertFalse(storage.exists(file_name))
            self.assertFalse(MediaDeletionRetry.objects.exists())

    def test_cleanup_rejects_paths_outside_the_storage_root(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            article = self.create_article_with_cover("Chemin invalide")
            storage = article.cover.storage._wrapped
            file_name = "../outside.png"

            with self.captureOnCommitCallbacks(execute=True):
                from apps.core.media_cleanup import delete_media_if_unused
                delete_media_if_unused(storage, file_name)

            self.assertFalse(MediaDeletionRetry.objects.exists())

    def test_administrative_delete_endpoints_use_the_central_cleanup(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            admin = get_user_model().objects.create_superuser(
                username="media-admin", email="media-admin@example.test", password="pass"
            )
            self.client.force_login(admin)
            article = self.create_article_with_cover("Depuis le panel")
            article_file = article.cover.name
            article_storage = article.cover.storage
            with self.captureOnCommitCallbacks(execute=True):
                article_response = self.client.post(
                    reverse("actualites_panel:delete", args=(article.pk,))
                )
            self.assertEqual(article_response.status_code, 302)
            self.assertFalse(article_storage.exists(article_file))

            project = Project.objects.create(
                title="Depuis le portfolio", excerpt="Résumé", description="Description",
                cover_alt="Visuel",
            )
            project.cover.save("portfolio.png", ContentFile(b"portfolio image"), save=True)
            project_file = project.cover.name
            project_storage = project.cover.storage
            with self.captureOnCommitCallbacks(execute=True):
                project_response = self.client.post(
                    reverse("portfolio_panel:delete", args=(project.pk,))
                )
            self.assertEqual(project_response.status_code, 302)
            self.assertFalse(project_storage.exists(project_file))

            sector = Sector.objects.create(name="Réseau")
            company = Company.objects.create(
                name="Entreprise", sector=sector, summary="Résumé", description="Description"
            )
            media = CompanyMedia.objects.create(company=company, title="Visuel")
            media.image.save("panel.png", ContentFile(b"panel image"), save=True)
            media_file = media.image.name
            media_storage = media.image.storage
            with self.captureOnCommitCallbacks(execute=True):
                media_response = self.client.post(
                    reverse("network_panel:media_delete", args=(company.pk, media.pk))
                )
            self.assertEqual(media_response.status_code, 302)
            self.assertFalse(media_storage.exists(media_file))
