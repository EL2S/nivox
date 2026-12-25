from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .forms import CompanyMediaForm, CommercialInquiryForm
from .models import Company, CompanyMedia, CompanyOffer, CommercialInquiry, Sector, safe_video_embed_url


class NetworkFixtureMixin:
    def make_company(self, name="Atelier Horizon", **overrides):
        sector, _ = Sector.objects.get_or_create(name="Services professionnels")
        values = {
            "sector": sector,
            "summary": f"Présentation de {name}",
            "description": "Présentation détaillée de l’entreprise.",
            "internal_notes": "NE DOIT PAS ÊTRE PUBLIC",
            "internal_contact_email": "interne@example.test",
            "is_published": True,
        }
        values.update(overrides)
        return Company.objects.create(name=name, **values)

    def inquiry_payload(self, **overrides):
        data = {
            "full_name": "Awa Diallo",
            "organization": "Atelier client",
            "email": "AWA@EXAMPLE.COM",
            "phone": "+221 77 000 00 00",
            "product_or_service": "Conception d’un site web",
            "quantity": "1 projet",
            "location": "Dakar",
            "message": "Merci de me recontacter.",
            "privacy_consent": "on",
            "website": "",
        }
        data.update(overrides)
        return data


class NetworkPublicTests(NetworkFixtureMixin, TestCase):
    def setUp(self):
        cache.clear()

    def test_catalog_lists_only_published_unarchived_companies_in_active_sectors(self):
        visible = self.make_company("Visible")
        self.make_company("Brouillon", is_published=False)
        self.make_company("Archivée", is_archived=True)
        self.make_company("Secteur masqué", sector=Sector.objects.create(name="Inactif", is_active=False))

        response = self.client.get(reverse("network:companies"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, visible.name)
        self.assertNotContains(response, "Brouillon")
        self.assertNotContains(response, "Archivée")
        self.assertNotContains(response, "Secteur masqué")
        self.assertNotContains(response, "NE DOIT PAS ÊTRE PUBLIC")
        self.assertNotContains(response, "interne@example.test")

    def test_search_sector_filter_and_pagination_work(self):
        alpha = self.make_company("Alpha Studio")
        beta = self.make_company("Beta Atelier", sector=Sector.objects.create(name="Industrie"))
        CompanyOffer.objects.create(company=alpha, name="Identité visuelle", is_published=True)
        for number in range(9):
            self.make_company(f"Entreprise {number:02}")

        search = self.client.get(reverse("network:companies"), {"q": "Identité visuelle"})
        filtered = self.client.get(reverse("network:companies"), {"secteur": beta.sector.slug})
        page = self.client.get(reverse("network:companies"), {"page": "2"})

        self.assertContains(search, alpha.name)
        self.assertNotContains(search, beta.name)
        self.assertContains(filtered, beta.name)
        self.assertEqual(page.context["page_obj"].number, 2)
        self.assertTrue(page.context["page_obj"].has_previous())

    def test_company_detail_shows_only_public_offer_and_media_and_prefills_offer(self):
        company = self.make_company()
        published = CompanyOffer.objects.create(company=company, name="Accompagnement numérique", is_published=True)
        CompanyOffer.objects.create(company=company, name="Brouillon confidentiel", is_published=False)
        response = self.client.get(reverse("network:company_detail", args=[company.slug]), {"offre": published.pk})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, published.name)
        self.assertNotContains(response, "Brouillon confidentiel")
        self.assertEqual(str(response.context["inquiry_form"].initial["offer"]), str(published.pk))
        self.assertNotContains(response, "NE DOIT PAS ÊTRE PUBLIC")
        self.assertNotContains(response, "interne@example.test")

    def test_public_inquiry_persists_consent_company_snapshot_and_history(self):
        company = self.make_company()
        offer = CompanyOffer.objects.create(company=company, name="Audit", is_published=True)
        payload = self.inquiry_payload(offer=str(offer.pk))

        response = self.client.post(reverse("network:company_detail", args=[company.slug]), payload)

        self.assertRedirects(response, reverse("network:inquiry_thanks"))
        inquiry = CommercialInquiry.objects.get()
        self.assertEqual(inquiry.company, company)
        self.assertEqual(inquiry.company_name_snapshot, company.name)
        self.assertEqual(inquiry.offer, offer)
        self.assertEqual(inquiry.email, "awa@example.com")
        self.assertTrue(inquiry.privacy_consent)
        self.assertIsNotNone(inquiry.consented_at)
        self.assertEqual(inquiry.events.count(), 1)

    def test_public_inquiry_rejects_missing_consent_and_offer_from_another_company(self):
        company = self.make_company("Entreprise A")
        other = self.make_company("Entreprise B")
        offer = CompanyOffer.objects.create(company=other, name="Offre B", is_published=True)
        payload = self.inquiry_payload(offer=str(offer.pk), privacy_consent="")

        response = self.client.post(reverse("network:company_detail", args=[company.slug]), payload)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(CommercialInquiry.objects.exists())
        self.assertTrue(response.context["inquiry_form"].errors)

    def test_honeypot_is_silently_discarded(self):
        company = self.make_company()
        payload = self.inquiry_payload(website="spam.example")

        response = self.client.post(reverse("network:company_detail", args=[company.slug]), payload)

        self.assertRedirects(response, reverse("network:inquiry_thanks"))
        self.assertFalse(CommercialInquiry.objects.exists())

    def test_general_inquiry_can_select_only_a_public_company(self):
        company = self.make_company()
        response = self.client.post(reverse("network:inquiry_create"), self.inquiry_payload(company=str(company.pk)))

        self.assertRedirects(response, reverse("network:inquiry_thanks"))
        self.assertEqual(CommercialInquiry.objects.get().company, company)

    def test_rate_limit_blocks_ninth_real_submission_from_same_address(self):
        for index in range(8):
            response = self.client.post(reverse("network:inquiry_create"), self.inquiry_payload(email=f"person{index}@example.com"))
            self.assertRedirects(response, reverse("network:inquiry_thanks"))
        blocked = self.client.post(reverse("network:inquiry_create"), self.inquiry_payload(email="ninth@example.com"))
        self.assertEqual(blocked.status_code, 200)
        self.assertContains(blocked, "Trop de demandes")
        self.assertEqual(CommercialInquiry.objects.count(), 8)


class NetworkValidationAndPermissionTests(NetworkFixtureMixin, TestCase):
    def test_media_requires_real_image_and_safe_video_source(self):
        company = self.make_company()
        fake_image = SimpleUploadedFile("photo.jpg", b"not an image", content_type="image/jpeg")
        form = CompanyMediaForm({"title": "Photo", "kind": "image", "is_published": "on"}, {"image": fake_image})
        media = CompanyMedia(company=company, title="Photo", kind=CompanyMedia.Kind.IMAGE, image=fake_image)

        self.assertFalse(form.is_valid())
        with self.assertRaises(Exception):
            media.full_clean()
        self.assertEqual(safe_video_embed_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ")
        self.assertEqual(safe_video_embed_url("https://example.com/video"), "")
        self.assertEqual(safe_video_embed_url("http://vimeo.com/123456"), "")

    def test_panel_requires_staff_and_feature_permission(self):
        company = self.make_company()
        user_model = get_user_model()
        ordinary_user = user_model.objects.create_user(username="visitor", password="pass")
        staff_without_role = user_model.objects.create_user(username="staff", password="pass", is_staff=True)

        response = self.client.get(reverse("network_panel:companies"))
        self.assertEqual(response.status_code, 302)
        self.client.force_login(ordinary_user)
        self.assertEqual(self.client.get(reverse("network_panel:companies")).status_code, 403)
        self.client.force_login(staff_without_role)
        self.assertEqual(self.client.get(reverse("network_panel:companies")).status_code, 403)

        staff_without_role.is_superuser = True
        staff_without_role.save(update_fields=["is_superuser"])
        self.client.force_login(staff_without_role)
        allowed = self.client.get(reverse("network_panel:company_detail", args=[company.pk]))
        self.assertEqual(allowed.status_code, 200)

    def test_inquiry_workflow_records_status_and_internal_history(self):
        company = self.make_company()
        inquiry = CommercialInquiry.objects.create(
            full_name="Awa Diallo", email="awa@example.com", company=company,
            product_or_service="Conseil", privacy_consent=True,
        )
        admin_user = get_user_model().objects.create_superuser(username="admin", email="admin@example.com", password="pass")
        self.client.force_login(admin_user)

        response = self.client.post(reverse("network_panel:inquiry_detail", args=[inquiry.pk]), {
            "status": CommercialInquiry.Status.CONTACTING,
            "assigned_to": "",
            "internal_notes": "Premier appel à organiser.",
            "note": "Demande qualifiée par NIVOX.",
        })

        self.assertRedirects(response, reverse("network_panel:inquiry_detail", args=[inquiry.pk]))
        inquiry.refresh_from_db()
        self.assertEqual(inquiry.status, CommercialInquiry.Status.CONTACTING)
        self.assertEqual(inquiry.internal_notes, "Premier appel à organiser.")
        event = inquiry.events.order_by("-pk").first()
        self.assertEqual(event.previous_status, CommercialInquiry.Status.NEW)
        self.assertEqual(event.new_status, CommercialInquiry.Status.CONTACTING)
        self.assertEqual(event.note, "Demande qualifiée par NIVOX.")

    def test_panel_does_not_render_sensitive_fields_in_public_detail(self):
        company = self.make_company()
        self.client.get(reverse("network:company_detail", args=[company.slug]))
        response = self.client.get(reverse("network:companies"))
        self.assertNotContains(response, company.internal_notes)
        self.assertNotContains(response, company.internal_contact_email)

    def test_public_inquiry_and_all_panel_management_screens_render(self):
        company = self.make_company()
        inquiry = CommercialInquiry.objects.create(
            full_name="Awa Diallo", email="awa@example.com", company=company,
            product_or_service="Conseil", privacy_consent=True,
        )
        admin_user = get_user_model().objects.create_superuser(username="admin", email="admin@example.com", password="pass")
        self.client.force_login(admin_user)
        urls = [
            reverse("network:inquiry_create"),
            reverse("network_panel:companies"),
            reverse("network_panel:company_create"),
            reverse("network_panel:company_update", args=[company.pk]),
            reverse("network_panel:sectors"),
            reverse("network_panel:sector_create"),
            reverse("network_panel:sector_update", args=[company.sector_id]),
            reverse("network_panel:offer_create", args=[company.pk]),
            reverse("network_panel:media_create", args=[company.pk]),
            reverse("network_panel:inquiries"),
            reverse("network_panel:inquiry_detail", args=[inquiry.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class NetworkPanelLayoutTests(NetworkFixtureMixin, TestCase):
    def setUp(self):
        self.admin_user = get_user_model().objects.create_superuser(
            username="panel-admin", email="panel-admin@example.test", password="pass"
        )
        self.client.force_login(self.admin_user)

    def test_sector_table_has_working_pagination(self):
        for number in range(21):
            Sector.objects.create(name=f"Secteur {number:02}")

        first_page = self.client.get(reverse("network_panel:sectors"))
        second_page = self.client.get(reverse("network_panel:sectors"), {"page": "2"})

        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(first_page.context["page_obj"].number, 1)
        self.assertTrue(first_page.context["page_obj"].has_next())
        self.assertContains(first_page, "Pagination des secteurs")
        self.assertEqual(second_page.context["page_obj"].number, 2)
        self.assertEqual(len(second_page.context["sectors"]), 1)

    def test_company_table_keeps_filtered_pagination_and_places_actions_above_table(self):
        sector = Sector.objects.create(name="Services")
        for number in range(21):
            self.make_company(f"Entreprise {number:02}", sector=sector)

        response = self.client.get(reverse("network_panel:companies"), {
            "q": "Entreprise", "secteur": str(sector.pk), "statut": "published",
        })

        self.assertEqual(response.context["page_obj"].paginator.count, 21)
        self.assertContains(response, "Gérer les secteurs")
        self.assertContains(response, "Demandes commerciales")
        self.assertLess(response.content.index(b"G\xc3\xa9rer les secteurs"), response.content.index(b"<table"))
        self.assertContains(response, f"q=Entreprise&amp;secteur={sector.pk}&amp;statut=published&amp;page=2")

    def test_company_publication_form_renders_display_order_as_a_regular_field(self):
        response = self.client.get(reverse("network_panel:company_create"))

        self.assertContains(response, 'class="panel-admin-field network-order-field"')
        self.assertContains(response, 'name="display_order"')
        self.assertContains(response, 'class="panel-admin-field network-checkbox-field"')
