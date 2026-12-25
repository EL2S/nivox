import logging

from django.conf import settings
from django.contrib.staticfiles.storage import staticfiles_storage
from django.urls import reverse

from .editorial_notifications import _site_url
from .mail import send_newsletter_email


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
    return send_newsletter_email(
        subject=f"NIVOX — {campaign.content_kind} : {title}",
        text_template="newsletter/emails/editorial_notification.txt",
        html_template="newsletter/emails/editorial_notification.html",
        context=context,
        recipient=delivery.recipient_email,
        unsubscribe_url=unsubscribe_url,
    )
