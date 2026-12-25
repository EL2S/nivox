from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from apps.actualites.models import Article
from apps.contacts.models import ContactMessage
from apps.core.models import ActivityLog, SiteSettings
from apps.portfolio.models import Project
from apps.newsletter.models import NewsletterSubscriber
from apps.network.models import Company, CompanyMedia, CompanyOffer, CommercialInquiry, Sector

SUPER_ADMIN = "Super Administrateur"
EDITOR = "Responsable des réalisations et actualités"
SETTINGS_MANAGER = "Responsable des paramètres et coordonnées"
CONTACTS_MANAGER = "Responsable des demandes de contact"
NETWORK_MANAGER = "Responsable du réseau professionnel"


def permission_set(model, codenames):
    content_type = ContentType.objects.get_for_model(model)
    return Permission.objects.filter(content_type=content_type, codename__in=codenames)


@transaction.atomic
def ensure_default_roles():
    """Create or synchronize the editable roles using Django's native Groups."""
    editor, _ = Group.objects.get_or_create(name=EDITOR)
    editor.permissions.set([
        *permission_set(Project, ("view_project", "add_project", "change_project", "delete_project")),
        *permission_set(Article, ("view_article", "add_article", "change_article", "delete_article")),
        *permission_set(NewsletterSubscriber, (
            "view_newslettersubscriber", "add_newslettersubscriber",
            "change_newslettersubscriber", "delete_newslettersubscriber", "manage_newsletter",
        )),
        *permission_set(SiteSettings, ("view_panel_dashboard",)),
    ])
    settings_manager, _ = Group.objects.get_or_create(name=SETTINGS_MANAGER)
    settings_manager.permissions.set(permission_set(
        SiteSettings, ("view_sitesettings", "change_sitesettings", "manage_site_settings", "view_panel_dashboard")
    ))
    contacts_manager, _ = Group.objects.get_or_create(name=CONTACTS_MANAGER)
    contacts_manager.permissions.set([
        *permission_set(ContactMessage, ("view_contactmessage", "manage_contact_messages")),
        *permission_set(SiteSettings, ("view_panel_dashboard",)),
    ])
    network_manager, _ = Group.objects.get_or_create(name=NETWORK_MANAGER)
    network_manager.permissions.set([
        *permission_set(Company, ("view_company", "add_company", "change_company", "delete_company", "manage_network")),
        *permission_set(Sector, ("view_sector", "add_sector", "change_sector", "delete_sector")),
        *permission_set(CompanyOffer, ("view_companyoffer", "add_companyoffer", "change_companyoffer", "delete_companyoffer")),
        *permission_set(CompanyMedia, ("view_companymedia", "add_companymedia", "change_companymedia", "delete_companymedia")),
        *permission_set(CommercialInquiry, ("view_commercialinquiry", "add_commercialinquiry", "change_commercialinquiry", "delete_commercialinquiry", "manage_commercial_inquiries")),
        *permission_set(SiteSettings, ("view_panel_dashboard",)),
    ])
    Group.objects.get_or_create(name=SUPER_ADMIN)
