from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import NewsletterSubscriber


class NewsletterPublicFlowTests(TestCase):
    def subscribe(self, email=" Test@Example.com ", **extra):
        data = {"email": email, "consent": "on", **extra}
        return self.client.post(reverse("newsletter:subscribe"), data)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend")
    def test_first_signup_is_normalized_and_saved_when_smtp_is_unavailable(self):
        response = self.subscribe()

        self.assertEqual(response.status_code, 302)
        subscriber = NewsletterSubscriber.objects.get()
        self.assertEqual(subscriber.email, "test@example.com")
        self.assertEqual(subscriber.status, NewsletterSubscriber.Status.ACTIVE)
        self.assertIsNotNone(subscriber.date_subscribed)
        self.assertEqual(len(mail.outbox), 0)

    def test_existing_active_address_is_not_duplicated(self):
        original = NewsletterSubscriber.objects.create(
            email="hello@example.com", status=NewsletterSubscriber.Status.ACTIVE
        )

        self.subscribe("HELLO@example.com")

        self.assertEqual(NewsletterSubscriber.objects.count(), 1)
        self.assertEqual(NewsletterSubscriber.objects.get().pk, original.pk)
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_email_and_missing_consent_are_rejected(self):
        self.client.post(reverse("newsletter:subscribe"), {"email": "bad", "consent": "on"})
        self.client.post(reverse("newsletter:subscribe"), {"email": "ok@example.com"})

        self.assertEqual(NewsletterSubscriber.objects.count(), 0)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        EMAIL_HOST="smtp.example.com",
        EMAIL_HOST_USER="sender@example.com",
        EMAIL_HOST_PASSWORD="not-a-real-password",
        DEFAULT_FROM_EMAIL="NIVOX <sender@example.com>",
    )
    def test_double_opt_in_requires_post_confirmation_and_sends_real_message(self):
        self.subscribe("person@example.com")

        subscriber = NewsletterSubscriber.objects.get(email="person@example.com")
        self.assertEqual(subscriber.status, NewsletterSubscriber.Status.PENDING)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].from_email, "NIVOX <sender@example.com>")
        self.assertEqual(mail.outbox[0].reply_to, ["sender@example.com"])
        text_body = mail.outbox[0].body
        self.assertIn(str(subscriber.token), text_body)
        self.assertEqual(len(mail.outbox[0].alternatives), 1)
        html_body, mime_type = mail.outbox[0].alternatives[0]
        self.assertEqual(mime_type, "text/html")
        self.assertIn("Confirmer mon inscription", html_body)
        self.assertIn(str(subscriber.token), html_body)
        self.assertIn("href=\"http://testserver/newsletter/confirmer/", html_body)

        confirmation_url = reverse("newsletter:confirm", kwargs={"token": subscriber.token})
        self.client.get(confirmation_url)
        subscriber.refresh_from_db()
        self.assertEqual(subscriber.status, NewsletterSubscriber.Status.PENDING)

        self.client.post(confirmation_url)
        subscriber.refresh_from_db()
        self.assertEqual(subscriber.status, NewsletterSubscriber.Status.ACTIVE)
        self.assertIsNotNone(subscriber.date_subscribed)

    def test_unsubscribe_requires_post_and_uses_unpredictable_token(self):
        subscriber = NewsletterSubscriber.objects.create(email="leave@example.com")
        url = reverse("newsletter:unsubscribe", kwargs={"token": subscriber.token})

        self.client.get(url)
        subscriber.refresh_from_db()
        self.assertEqual(subscriber.status, NewsletterSubscriber.Status.ACTIVE)

        response = self.client.post(url)
        subscriber.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(subscriber.status, NewsletterSubscriber.Status.UNSUBSCRIBED)
        self.assertIsNotNone(subscriber.date_unsubscribed)
        self.assertNotEqual(url.rstrip("/").rsplit("/", 1)[-1], str(subscriber.pk))

    def test_one_click_unsubscribe_post_does_not_require_browser_csrf_token(self):
        from django.test import Client

        subscriber = NewsletterSubscriber.objects.create(email="one-click@example.com")
        client = Client(enforce_csrf_checks=True)
        response = client.post(reverse("newsletter:unsubscribe", kwargs={"token": subscriber.token}), {
            "List-Unsubscribe": "One-Click",
        })
        subscriber.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(subscriber.status, NewsletterSubscriber.Status.UNSUBSCRIBED)

    def test_unsubscribed_address_can_subscribe_again(self):
        subscriber = NewsletterSubscriber.objects.create(
            email="again@example.com", status=NewsletterSubscriber.Status.UNSUBSCRIBED
        )
        old_token = subscriber.token

        self.subscribe("again@example.com")

        subscriber.refresh_from_db()
        self.assertEqual(NewsletterSubscriber.objects.count(), 1)
        self.assertEqual(subscriber.status, NewsletterSubscriber.Status.ACTIVE)
        self.assertIsNone(subscriber.date_unsubscribed)
        self.assertNotEqual(subscriber.token, old_token)

    def test_honeypot_submission_is_ignored(self):
        self.subscribe("bot@example.com", website="filled in")
        self.assertFalse(NewsletterSubscriber.objects.exists())

    def test_homepage_contains_newsletter_form(self):
        response = self.client.get(reverse("pages:accueil"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "id=\"newsletter\"")
        self.assertContains(response, reverse("newsletter:subscribe"))


class NewsletterPanelTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="newsletter-editor", password="safe-test-password", is_staff=True
        )
        self.user.user_permissions.add(
            Permission.objects.get(codename="view_panel_dashboard"),
            Permission.objects.get(codename="manage_newsletter"),
        )
        self.client.force_login(self.user)
        self.first = NewsletterSubscriber.objects.create(email="a@example.com")
        self.second = NewsletterSubscriber.objects.create(
            email="b@example.com", status=NewsletterSubscriber.Status.UNSUBSCRIBED
        )

    def test_search_and_status_filter(self):
        response = self.client.get(reverse("newsletter_panel:list"), {"q": "a@", "status": "active"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "a@example.com")
        self.assertNotContains(response, "b@example.com")

    def test_bulk_unsubscribe_keeps_record_and_sets_date(self):
        response = self.client.post(reverse("newsletter_panel:action"), {
            "action": "unsubscribe", "selected": [self.first.pk],
        })

        self.assertRedirects(response, reverse("newsletter_panel:list"))
        self.first.refresh_from_db()
        self.assertEqual(self.first.status, NewsletterSubscriber.Status.UNSUBSCRIBED)
        self.assertIsNotNone(self.first.date_unsubscribed)
        self.assertEqual(NewsletterSubscriber.objects.count(), 2)

    def test_delete_requires_confirmation_then_removes_record(self):
        confirm = self.client.get(reverse("newsletter_panel:delete", args=[self.first.pk]))
        self.assertEqual(confirm.status_code, 200)
        self.assertContains(confirm, "Supprimer définitivement")

        response = self.client.post(reverse("newsletter_panel:delete", args=[self.first.pk]))
        self.assertRedirects(response, reverse("newsletter_panel:list"))
        self.assertFalse(NewsletterSubscriber.objects.filter(pk=self.first.pk).exists())

    def test_user_without_newsletter_permission_cannot_view_panel(self):
        self.user.user_permissions.remove(Permission.objects.get(codename="manage_newsletter"))

        response = self.client.get(reverse("newsletter_panel:list"))

        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_redirected_to_panel_login(self):
        self.client.logout()

        response = self.client.get(reverse("newsletter_panel:list"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("core:panel_login"), response["Location"])
