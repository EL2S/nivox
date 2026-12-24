from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.core.permissions import CONTACTS_MANAGER, ensure_default_roles
from apps.core.models import ActivityLog

from .models import ContactMessage


@override_settings(
    DEFAULT_FROM_EMAIL="contact@nivox.example",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_HOST="smtp.nivox.example",
)
class ContactWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_default_roles()
        User = get_user_model()
        cls.manager = User.objects.create_user(
            "contacts", password="Strong-Password-72!", is_staff=True
        )
        cls.manager.groups.add(Group.objects.get(name=CONTACTS_MANAGER))

    def valid_contact_data(self, **overrides):
        data = {
            "name": "Amina Ali",
            "email": "amina@example.test",
            "organization": "Atelier Amina",
            "phone": "+269 321 45 67",
            "subject": ContactMessage.Subject.COMMUNICATION,
            "message": "Nous souhaitons créer une identité visuelle pour notre activité.",
            "privacy_consent": "on",
            "website": "",
        }
        data.update(overrides)
        return data

    def test_valid_request_is_saved_and_routed_with_acknowledgement(self):
        from apps.core.models import SiteSettings

        SiteSettings.objects.create(
            email_general="bonjour@nivox.example",
            email_commercial="projets@nivox.example",
        )
        response = self.client.post(
            reverse("contacts:envoyer"), self.valid_contact_data()
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(ContactMessage.objects.get().status, ContactMessage.Status.NEW)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[0].to, ["projets@nivox.example"])
        self.assertEqual(mail.outbox[0].reply_to, ["amina@example.test"])
        self.assertEqual(mail.outbox[1].to, ["amina@example.test"])

    def test_request_without_privacy_consent_is_not_saved(self):
        response = self.client.post(
            reverse("contacts:envoyer"),
            self.valid_contact_data(privacy_consent=""),
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertEqual(mail.outbox, [])

    def test_honeypot_submission_is_discarded(self):
        response = self.client.post(
            reverse("contacts:envoyer"),
            self.valid_contact_data(website="https://spam.example"),
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertEqual(mail.outbox, [])

    def test_contacts_panel_requires_contact_permission(self):
        response = self.client.get(reverse("core:panel_contacts"))
        self.assertEqual(response.status_code, 302)

        self.client.force_login(self.manager)
        response = self.client.get(reverse("core:panel_contacts"))
        self.assertEqual(response.status_code, 200)

    def test_filter_search_and_status_update_are_scoped_to_manager(self):
        match = ContactMessage.objects.create(
            name="Amina Ali", email="amina@example.test",
            subject=ContactMessage.Subject.WEBSITE,
            message="Création d’un site vitrine pour notre association.",
        )
        ContactMessage.objects.create(
            name="Moussa", email="moussa@example.test",
            subject=ContactMessage.Subject.OTHER,
            message="Question sur les horaires d’ouverture.",
        )
        self.client.force_login(self.manager)

        response = self.client.get(
            reverse("core:panel_contacts"),
            {"q": "association", "status": ContactMessage.Status.NEW},
        )
        self.assertContains(response, "Amina Ali")
        self.assertNotContains(response, "Moussa")

        response = self.client.post(
            reverse("core:panel_contact_detail", args=[match.pk]),
            {"status": ContactMessage.Status.IN_PROGRESS},
        )
        self.assertEqual(response.status_code, 302)
        match.refresh_from_db()
        self.assertEqual(match.status, ContactMessage.Status.IN_PROGRESS)
        self.assertTrue(ActivityLog.objects.filter(action="contact.status_updated").exists())
