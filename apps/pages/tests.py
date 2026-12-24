from django.test import TestCase
from django.urls import reverse


class PublicPageSmokeTests(TestCase):
    def test_primary_public_pages_render(self):
        for route_name in (
            "pages:accueil",
            "pages:a_propos",
            "pages:services",
            "portfolio:liste",
            "actualites:liste",
        ):
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name))
                self.assertEqual(response.status_code, 200)
                self.assertIn('<html lang="fr">', response.content.decode())
