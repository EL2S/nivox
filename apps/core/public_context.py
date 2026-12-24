from django.core.cache import cache
from django.db.utils import OperationalError, ProgrammingError

from apps.core.models import SiteSettings


def site_settings(request):
    settings_obj = cache.get("nivox_site_settings")
    if settings_obj is None:
        try:
            settings_obj = SiteSettings.objects.filter(pk=1).first()
        except (OperationalError, ProgrammingError):
            # Public pages remain available during a fresh installation before
            # the contact-settings migration has been applied.
            settings_obj = None
        if settings_obj is None:
            settings_obj = SiteSettings(
                phone_primary="", phone_secondary="", whatsapp_phone="",
                email_general="", email_commercial="", email_support="",
            )
        cache.set("nivox_site_settings", settings_obj, 60)
    return {"site_settings": settings_obj}
