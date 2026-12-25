from unittest.mock import patch

from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.actualites.models import Article
from apps.network.models import Company, Sector
from apps.portfolio.models import Project

from .editorial_delivery import process_editorial_notifications
from .models import EditorialCampaign, NewsletterDelivery, NewsletterSubscriber


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_HOST="smtp.example.com",
    EMAIL_HOST_USER="sender@example.com",
    EMAIL_HOST_PASSWORD="not-a-real-password",
    DEFAULT_FROM_EMAIL="NIVOX <sender@example.com>",
    NEWSLETTER_FROM_EMAIL="NIVOX <sender@example.com>",
    NEWSLETTER_REPLY_TO="replies@example.com",
    PUBLIC_SITE_URL="https://nivoxsarl.pythonanywhere.com",
)
class EditorialNotificationTests(TestCase):
    def test_only_newly_public_editorial_content_is_queued(self):
        draft = Article.objects.create(title="Brouillon", excerpt="Résumé", body="Texte")
        self.assertFalse(EditorialCampaign.objects.exists())
        draft.is_published = True
        draft.save()
        campaign = EditorialCampaign.objects.get(object_id=draft.pk)
        self.assertIn("/actualites/", campaign.public_url)
        self.assertEqual(campaign.content_kind, "Actualité")

        draft.title = "Titre mis à jour"
        draft.save()
        self.assertEqual(EditorialCampaign.objects.count(), 1)

    def test_unpublishing_before_delivery_cancels_campaign(self):
        article = Article.objects.create(title="À retirer", excerpt="Résumé", body="Texte", is_published=True)
        campaign = EditorialCampaign.objects.get(object_id=article.pk)
        article.is_published = False
        article.save()
        campaign.refresh_from_db()
        self.assertEqual(campaign.status, EditorialCampaign.Status.CANCELLED)
        self.assertIsNotNone(campaign.finished_at)

    def test_project_and_public_company_queue_with_public_detail_urls(self):
        project = Project.objects.create(
            title="Projet NIVOX", excerpt="Résumé projet", description="Description",
            cover_alt="Couverture", is_published=True,
        )
        sector = Sector.objects.create(name="Numérique")
        company = Company.objects.create(
            name="Entreprise NIVOX", sector=sector, summary="Résumé entreprise",
            description="Description", is_published=True,
        )
        campaigns = {item.content_kind: item for item in EditorialCampaign.objects.all()}
        self.assertEqual(campaigns["Réalisation"].public_url, f"https://nivoxsarl.pythonanywhere.com{reverse('portfolio:detail', kwargs={'slug': project.slug})}")
        self.assertEqual(campaigns["Entreprise du réseau"].public_url, f"https://nivoxsarl.pythonanywhere.com{reverse('network:company_detail', kwargs={'slug': company.slug})}")

    def test_inactive_sector_company_is_queued_when_sector_opens_and_cancelled_when_closed(self):
        sector = Sector.objects.create(name="Désactivé", is_active=False)
        company = Company.objects.create(name="Privée", sector=sector, summary="Résumé", description="Détails", is_published=True)
        self.assertFalse(EditorialCampaign.objects.exists())
        sector.is_active = True
        sector.save()
        campaign = EditorialCampaign.objects.get(object_id=company.pk)
        self.assertEqual(campaign.status, EditorialCampaign.Status.QUEUED)
        sector.is_active = False
        sector.save()
        campaign.refresh_from_db()
        self.assertEqual(campaign.status, EditorialCampaign.Status.CANCELLED)

    def test_worker_sends_individual_html_and_text_to_confirmed_active_audience(self):
        NewsletterSubscriber.objects.create(email="active@example.com", status=NewsletterSubscriber.Status.ACTIVE)
        NewsletterSubscriber.objects.create(email="pending@example.com", status=NewsletterSubscriber.Status.PENDING)
        NewsletterSubscriber.objects.create(email="left@example.com", status=NewsletterSubscriber.Status.UNSUBSCRIBED)
        Article.objects.create(title="Publication NIVOX", excerpt="Un résumé clair.", body="Texte", is_published=True)

        result = process_editorial_notifications()

        campaign = EditorialCampaign.objects.get()
        self.assertEqual(result["sent"], 1)
        self.assertEqual(campaign.status, EditorialCampaign.Status.SENT)
        self.assertEqual(campaign.recipient_count, 1)
        self.assertEqual(NewsletterDelivery.objects.count(), 1)
        self.assertEqual(NewsletterDelivery.objects.get().status, NewsletterDelivery.Status.SENT)
        from django.core import mail
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["active@example.com"])
        self.assertEqual(message.from_email, "NIVOX <sender@example.com>")
        self.assertEqual(message.reply_to, ["replies@example.com"])
        self.assertIn("/newsletter/desabonnement/", message.extra_headers["List-Unsubscribe"])
        self.assertEqual(message.extra_headers["List-Unsubscribe-Post"], "List-Unsubscribe=One-Click")
        self.assertIn(campaign.public_url, message.body)
        self.assertEqual(message.alternatives[0][1], "text/html")
        self.assertIn("Découvrir sur NIVOX", message.alternatives[0][0])
        self.assertIn("Se désabonner", message.alternatives[0][0])

    def test_publication_commit_triggers_immediate_delivery_once(self):
        NewsletterSubscriber.objects.bulk_create([
            NewsletterSubscriber(email=f"immediate-{index}@example.com") for index in range(51)
        ])
        with patch("apps.newsletter.editorial_mail.send_editorial_delivery", return_value=True) as send:
            with self.captureOnCommitCallbacks(execute=True):
                Article.objects.create(title="Immédiate", excerpt="Résumé", body="Texte", is_published=True)
        campaign = EditorialCampaign.objects.get()
        self.assertEqual(campaign.status, EditorialCampaign.Status.SENT)
        self.assertEqual(send.call_count, 51)
        article = Article.objects.get(pk=campaign.object_id)
        article.excerpt = "Un simple changement"
        article.save()
        self.assertEqual(send.call_count, 51)

    def test_three_active_subscribers_each_receive_one_publication_email(self):
        active_addresses = {
            "fezam78s@gmail.com",
            "elassadhafez1@gmail.com",
            "hafezelassadalhadhur@gmail.com",
        }
        NewsletterSubscriber.objects.bulk_create([
            NewsletterSubscriber(email=email, status=NewsletterSubscriber.Status.ACTIVE)
            for email in active_addresses
        ])
        NewsletterSubscriber.objects.create(
            email="unsubscribed@example.com",
            status=NewsletterSubscriber.Status.UNSUBSCRIBED,
        )
        Article.objects.create(
            title="Test de diffusion", excerpt="Résumé", body="Texte", is_published=True
        )

        first = process_editorial_notifications()
        second = process_editorial_notifications()

        deliveries = list(NewsletterDelivery.objects.order_by("recipient_email"))
        self.assertEqual(first["sent"], 3)
        self.assertEqual(second["sent"], 0)
        self.assertEqual({delivery.recipient_email for delivery in deliveries}, active_addresses)
        self.assertTrue(all(delivery.status == NewsletterDelivery.Status.SENT for delivery in deliveries))
        self.assertTrue(all(delivery.attempts == 1 for delivery in deliveries))

    def test_unsubscribe_before_delivery_is_skipped(self):
        subscriber = NewsletterSubscriber.objects.create(email="leave@example.com")
        article = Article.objects.create(title="Publication", excerpt="Résumé", body="Texte", is_published=True)
        campaign = EditorialCampaign.objects.get(object_id=article.pk)
        campaign.audience_ready = True
        campaign.status = EditorialCampaign.Status.SENDING
        campaign.save(update_fields=("audience_ready", "status"))
        NewsletterDelivery.objects.create(campaign=campaign, subscriber=subscriber, recipient_email=subscriber.email)
        subscriber.unsubscribe()

        result = process_editorial_notifications()

        delivery = NewsletterDelivery.objects.get()
        self.assertEqual(delivery.status, NewsletterDelivery.Status.SKIPPED)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(campaign.deliveries.count(), 1)

    def test_smtp_failure_is_recorded_for_manual_retry(self):
        NewsletterSubscriber.objects.create(email="retry@example.com")
        Article.objects.create(title="Réessai", excerpt="Résumé", body="Texte", is_published=True)

        with patch("apps.newsletter.editorial_mail.send_editorial_delivery", side_effect=OSError("SMTP indisponible")):
            first = process_editorial_notifications()
        delivery = NewsletterDelivery.objects.get()
        self.assertEqual(first["failed"], 1)
        self.assertEqual(delivery.status, NewsletterDelivery.Status.FAILED)
        self.assertIn("SMTP indisponible", delivery.last_error)

    def test_history_panel_shows_campaign_without_exposing_delivery_addresses(self):
        NewsletterSubscriber.objects.create(email="private@example.com")
        Article.objects.create(title="Historique", excerpt="Résumé", body="Texte", is_published=True)
        campaign = EditorialCampaign.objects.get()
        NewsletterDelivery.objects.create(campaign=campaign, recipient_email="private@example.com")
        user = self.client
        from django.contrib.auth import get_user_model
        from django.contrib.auth.models import Permission
        account = get_user_model().objects.create_user(username="newsletter-test", password="safe-test-password", is_staff=True)
        account.user_permissions.add(Permission.objects.get(codename="view_panel_dashboard"), Permission.objects.get(codename="manage_newsletter"))
        user.force_login(account)

        response = user.get(reverse("newsletter_panel:campaigns"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Historique")
        self.assertNotContains(response, "private@example.com")

    def test_failed_campaign_can_be_retried_from_newsletter_panel(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.models import Permission

        campaign = EditorialCampaign.objects.create(
            content_type=ContentType.objects.get_for_model(NewsletterSubscriber),
            object_id=9001,
            content_kind="Actualité",
            content_title="À renvoyer",
            public_url="https://nivoxsarl.pythonanywhere.com/actualites/a-renvoyer/",
            available_at=timezone.now(),
            status=EditorialCampaign.Status.FAILED,
            audience_ready=True,
            failed_count=1,
        )
        delivery = NewsletterDelivery.objects.create(
            campaign=campaign,
            recipient_email="retry@example.com",
            status=NewsletterDelivery.Status.FAILED,
            last_error="SMTP indisponible",
        )
        user = get_user_model().objects.create_user(username="retry-editor", password="safe-test-password", is_staff=True)
        user.user_permissions.add(
            Permission.objects.get(codename="view_panel_dashboard"),
            Permission.objects.get(codename="manage_newsletter"),
        )
        self.client.force_login(user)

        with patch("apps.newsletter.editorial_delivery.dispatch_editorial_campaign") as dispatch:
            response = self.client.post(reverse("newsletter_panel:campaign_retry", args=[campaign.pk]))

        self.assertRedirects(response, reverse("newsletter_panel:campaigns"))
        delivery.refresh_from_db()
        campaign.refresh_from_db()
        self.assertEqual(delivery.status, NewsletterDelivery.Status.PENDING)
        self.assertEqual(campaign.status, EditorialCampaign.Status.SENDING)
        dispatch.assert_called_once_with(campaign.pk, using="default")
