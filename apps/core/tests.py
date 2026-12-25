from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.core.models import SiteSettings
from apps.core.permissions import EDITOR, SETTINGS_MANAGER, ensure_default_roles


class PanelRoleAndSettingsTests(TestCase):
    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        ensure_default_roles()
        cls.User = get_user_model()
        cls.superadmin = cls.User.objects.create_superuser("root", "root@example.test", "Strong-Pass-937!")
        cls.editor = cls.User.objects.create_user("editor", "editor@example.test", "Strong-Pass-937!", is_staff=True)
        cls.editor.groups.add(Group.objects.get(name=EDITOR))
        cls.settings_user = cls.User.objects.create_user("settings", "settings@example.test", "Strong-Pass-937!", is_staff=True)
        cls.settings_user.groups.add(Group.objects.get(name=SETTINGS_MANAGER))

    def test_roles_combine_native_permissions(self):
        self.assertTrue(self.editor.has_perm("portfolio.add_project"))
        self.assertTrue(self.editor.has_perm("actualites.change_article"))
        self.assertFalse(self.editor.has_perm("core.manage_site_settings"))
        self.assertTrue(self.settings_user.has_perm("core.manage_site_settings"))
        self.assertTrue(self.settings_user.has_perm("core.view_panel_dashboard"))
        self.assertFalse(self.settings_user.has_perm("portfolio.add_project"))
        combined = self.User.objects.create_user("combined", password="Strong-Pass-937!", is_staff=True)
        combined.groups.add(Group.objects.get(name=EDITOR), Group.objects.get(name=SETTINGS_MANAGER))
        self.assertTrue(combined.has_perm("portfolio.add_project"))
        self.assertTrue(combined.has_perm("core.manage_site_settings"))

    def test_editor_cannot_open_settings_directly(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse("core:panel_settings"))
        self.assertEqual(response.status_code, 403)

    def test_settings_manager_cannot_open_content_create(self):
        self.client.force_login(self.settings_user)
        response = self.client.get(reverse("portfolio_panel:create"))
        self.assertEqual(response.status_code, 403)

    def test_contacts_whatsapp_url_uses_international_digits(self):
        settings_obj = SiteSettings.objects.create(pk=1, whatsapp_phone="+269 321-45 67")
        self.assertEqual(settings_obj.whatsapp_url, "https://wa.me/2693214567")

    def test_public_contact_details_use_saved_settings(self):
        SiteSettings.objects.create(pk=1, phone_primary="+269 321 45 67", whatsapp_phone="+269 321 45 67", email_general="hello@example.test")
        response = self.client.get(reverse("pages:accueil"))
        self.assertContains(response, "https://wa.me/2693214567")
        self.assertContains(response, "mailto:hello%40example.test")
        self.assertContains(response, "+269 321 45 67")

    def test_last_superadmin_cannot_be_disabled(self):
        self.client.force_login(self.superadmin)
        response = self.client.post(reverse("core:panel_user_toggle", args=[self.superadmin.pk]))
        self.superadmin.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.superadmin.is_active)


    def test_superadmin_can_create_a_staff_user_with_hashed_password_and_role(self):
        self.client.force_login(self.superadmin)
        role = Group.objects.get(name=EDITOR)
        response = self.client.post(reverse("core:panel_user_create"), {
            "first_name": "Amina", "last_name": "Ali", "username": "amina",
            "email": "amina@example.test", "is_active": "on", "roles": [role.pk],
            "password1": "Another-Strong-Password-83!", "password2": "Another-Strong-Password-83!",
        })
        self.assertEqual(response.status_code, 302)
        created = self.User.objects.get(username="amina")
        self.assertTrue(created.is_staff)
        self.assertTrue(created.check_password("Another-Strong-Password-83!"))
        self.assertTrue(created.has_perm("portfolio.add_project"))

    def test_settings_role_can_save_contact_details(self):
        self.client.force_login(self.settings_user)
        response = self.client.post(reverse("core:panel_settings"), {
            "phone_primary": "+269 321 45 67", "phone_secondary": "",
            "whatsapp_phone": "+269 321 45 67", "email_general": "hello@example.test",
            "email_commercial": "sales@example.test", "email_support": "help@example.test",
        })
        self.assertEqual(response.status_code, 302)
        saved = SiteSettings.objects.get(pk=1)
        self.assertEqual(saved.whatsapp_url, "https://wa.me/2693214567")
        self.assertEqual(saved.email_support, "help@example.test")

    def test_editor_can_sign_in_and_reach_dashboard(self):
        response = self.client.post(reverse("core:panel_login"), {
            "username": "editor", "password": "Strong-Pass-937!",
        })
        self.assertRedirects(response, reverse("core:panel_dashboard"), fetch_redirect_response=False)
        dashboard = self.client.get(reverse("core:panel_dashboard"))
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, 'class="panel-sidebar"')
        self.assertContains(dashboard, 'class="panel-sidebar-toggle"')
        self.assertContains(dashboard, 'alt="NIVOX"')
        self.assertNotContains(dashboard, "ESPACE DE GESTION")

    def test_shared_sidebar_has_ordered_links_and_header_has_no_navigation(self):
        self.client.force_login(self.superadmin)
        response = self.client.get(reverse("core:panel_dashboard"))
        html = response.content.decode()
        sidebar = html.split('<nav class="panel-cms-nav"', 1)[1].split("</nav>", 1)[0]
        labels = [
            "Tableau de bord", "Réalisations", "Actualités", "Demandes", "Newsletter",
            "Réseau", "Demandes réseau", "Utilisateurs", "Paramètres", "Historique",
        ]
        positions = [sidebar.index(label) for label in labels]
        self.assertEqual(positions, sorted(positions))
        topbar = html.split('<header class="panel-topbar">', 1)[1].split("</header>", 1)[0]
        self.assertNotIn("panel-cms-nav", topbar)
        self.assertIn('aria-current="page"', sidebar)
        self.assertContains(response, 'data-panel-menu-toggle')

    def test_staff_without_role_cannot_manage_content(self):
        unassigned = self.User.objects.create_user("unassigned", password="Strong-Pass-937!", is_staff=True)
        self.client.force_login(unassigned)
        response = self.client.get(reverse("portfolio_panel:list"))
        self.assertEqual(response.status_code, 403)
