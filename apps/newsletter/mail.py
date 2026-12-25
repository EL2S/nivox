import logging

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse


logger = logging.getLogger(__name__)


def email_delivery_configured():
    """True only for a real configured backend; console output is not delivery."""
    backend = getattr(settings, "EMAIL_BACKEND", "")
    if not backend or backend.endswith("console.EmailBackend"):
        return False
    if not getattr(settings, "EMAIL_HOST", "") or not getattr(settings, "DEFAULT_FROM_EMAIL", ""):
        return False
    username = getattr(settings, "EMAIL_HOST_USER", "")
    password = getattr(settings, "EMAIL_HOST_PASSWORD", "")
    return bool(username) == bool(password)


def send_subscription_confirmation(request, subscriber):
    url = request.build_absolute_uri(
        reverse("newsletter:confirm", kwargs={"token": subscriber.token})
    )
    try:
        return send_mail(
            subject="Confirmez votre inscription à la newsletter NIVOX",
            message=(
                "Bonjour,\n\n"
                "Pour confirmer votre inscription aux actualités NIVOX, ouvrez ce lien :\n"
                f"{url}\n\n"
                "Si vous n’êtes pas à l’origine de cette demande, ignorez ce message.\n\n"
                "L’équipe NIVOX"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[subscriber.email],
            fail_silently=False,
        ) == 1
    except Exception:
        logger.exception("Échec d’envoi de confirmation newsletter pour l’abonné %s", subscriber.pk)
        return False
