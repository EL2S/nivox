import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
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
        context = {"confirmation_url": url}
        sender = settings.NEWSLETTER_FROM_EMAIL or settings.DEFAULT_FROM_EMAIL
        reply_to = settings.NEWSLETTER_REPLY_TO or settings.EMAIL_HOST_USER or sender
        message = EmailMultiAlternatives(
            subject="Confirmez votre inscription à la newsletter NIVOX",
            body=render_to_string("newsletter/emails/confirmation.txt", context),
            from_email=sender,
            to=[subscriber.email],
            reply_to=[reply_to] if reply_to else None,
        )
        message.attach_alternative(
            render_to_string("newsletter/emails/confirmation.html", context),
            "text/html",
        )
        return message.send(fail_silently=False) == 1
    except Exception:
        logger.exception("Échec d’envoi de confirmation newsletter pour l’abonné %s", subscriber.pk)
        return False
