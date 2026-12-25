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


def send_newsletter_email(*, subject, text_template, html_template, context, recipient, unsubscribe_url=""):
    """Send all newsletter messages through one sender, reply-to and MIME path."""
    sender = settings.NEWSLETTER_FROM_EMAIL or settings.DEFAULT_FROM_EMAIL
    reply_to = settings.NEWSLETTER_REPLY_TO or settings.EMAIL_HOST_USER or sender
    headers = {}
    if unsubscribe_url:
        headers.update({
            "List-Unsubscribe": f"<{unsubscribe_url}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        })

    message = EmailMultiAlternatives(
        subject=subject,
        body=render_to_string(text_template, context),
        from_email=sender,
        to=[recipient],
        reply_to=[reply_to] if reply_to else None,
        headers=headers,
    )
    message.attach_alternative(render_to_string(html_template, context), "text/html")
    return message.send(fail_silently=False) == 1


def send_subscription_confirmation(request, subscriber):
    url = request.build_absolute_uri(
        reverse("newsletter:confirm", kwargs={"token": subscriber.token})
    )
    try:
        context = {"confirmation_url": url}
        return send_newsletter_email(
            subject="Confirmez votre inscription à la newsletter NIVOX",
            text_template="newsletter/emails/confirmation.txt",
            html_template="newsletter/emails/confirmation.html",
            context=context,
            recipient=subscriber.email,
        )
    except Exception:
        logger.exception("Échec d’envoi de confirmation newsletter pour l’abonné %s", subscriber.pk)
        return False
