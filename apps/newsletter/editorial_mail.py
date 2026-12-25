import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.contrib.staticfiles.storage import staticfiles_storage
from django.template.loader import render_to_string
from django.urls import reverse

from .editorial_notifications import _site_url


logger = logging.getLogger(__name__)


def send_editorial_delivery(delivery):
    campaign = delivery.campaign
    unsubscribe_url = _site_url(
        reverse("newsletter:unsubscribe", kwargs={"token": delivery.subscriber.token})
    )
    try:
        logo_url = _site_url(staticfiles_storage.url("images/IMG_6198.PNG"))
    except (ValueError, OSError):
        logger.exception("Impossible de construire l’URL du logo de l’e-mail newsletter.")
        logo_url = ""
    context = {
        "campaign": campaign,
        "unsubscribe_url": unsubscribe_url,
        "logo_url": logo_url,
        "site_url": settings.PUBLIC_SITE_URL,
    }
    title = " ".join(campaign.content_title.split())[:180]
    subject = f"NIVOX — {campaign.content_kind} : {title}"
    sender = settings.NEWSLETTER_FROM_EMAIL or settings.DEFAULT_FROM_EMAIL
    reply_to = settings.NEWSLETTER_REPLY_TO or settings.EMAIL_HOST_USER or sender
    message = EmailMultiAlternatives(
        subject=subject,
        body=render_to_string("newsletter/emails/editorial_notification.txt", context),
        from_email=sender,
        to=[delivery.recipient_email],
        reply_to=[reply_to] if reply_to else None,
        headers={
            "List-Unsubscribe": f"<{unsubscribe_url}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        },
    )
    message.attach_alternative(
        render_to_string("newsletter/emails/editorial_notification.html", context),
        "text/html",
    )
    sent = message.send(fail_silently=False) == 1
    if not sent:
        logger.error("Le serveur mail n’a confirmé aucun message pour la notification #%s", campaign.pk)
    return sent
