"""Database-backed newsletter campaign processing and immediate dispatch."""

import logging
from datetime import timedelta
from itertools import islice

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from .mail import email_delivery_configured
from .models import EditorialCampaign, NewsletterDelivery, NewsletterSubscriber


logger = logging.getLogger(__name__)
STALE_DELIVERY_AFTER = timedelta(hours=1)


def _finish_campaign(campaign):
    rows = campaign.deliveries.aggregate(
        total=Count("pk"),
        sent=Count("pk", filter=Q(status=NewsletterDelivery.Status.SENT)),
        failed=Count("pk", filter=Q(status=NewsletterDelivery.Status.FAILED)),
        skipped=Count("pk", filter=Q(status=NewsletterDelivery.Status.SKIPPED)),
        pending=Count("pk", filter=Q(status__in=(NewsletterDelivery.Status.PENDING, NewsletterDelivery.Status.SENDING))),
    )
    if rows["pending"]:
        campaign.status = EditorialCampaign.Status.SENDING
        campaign.finished_at = None
    elif not rows["total"]:
        campaign.status = EditorialCampaign.Status.EMPTY
        campaign.finished_at = timezone.now()
    else:
        campaign.status = (
            EditorialCampaign.Status.FAILED if rows["failed"] and not rows["sent"]
            else EditorialCampaign.Status.PARTIAL if rows["failed"] or rows["skipped"]
            else EditorialCampaign.Status.SENT
        )
        campaign.finished_at = timezone.now()
    campaign.recipient_count = rows["total"]
    campaign.sent_count = rows["sent"]
    campaign.failed_count = rows["failed"]
    campaign.skipped_count = rows["skipped"]
    errors = list(campaign.deliveries.filter(
        status__in=(NewsletterDelivery.Status.FAILED, NewsletterDelivery.Status.PENDING)
    ).exclude(last_error="").values_list("last_error", flat=True)[:3])
    campaign.last_error = "\n".join(errors)
    campaign.save(update_fields=("status", "finished_at", "recipient_count", "sent_count", "failed_count", "skipped_count", "last_error"))


def process_editorial_notifications(batch_size=50, max_campaigns=20, using="default", campaign_id=None):
    """Send up to batch_size messages per due campaign; safe to invoke periodically."""
    if not email_delivery_configured():
        logger.warning("Notifications éditoriales en attente : le serveur SMTP NIVOX n’est pas configuré.")
        campaigns = EditorialCampaign.objects.using(using).filter(
            status__in=(EditorialCampaign.Status.QUEUED, EditorialCampaign.Status.SENDING),
            available_at__lte=timezone.now(),
        )
        if campaign_id is not None:
            campaigns = campaigns.filter(pk=campaign_id)
        campaigns.update(last_error="Configuration SMTP indisponible dans ce processus Django.")
        return {"campaigns": 0, "sent": 0, "failed": 0, "skipped": 0, "deferred": True}

    now = timezone.now()
    totals = {"campaigns": 0, "sent": 0, "failed": 0, "skipped": 0, "deferred": False}
    due_campaigns = EditorialCampaign.objects.using(using).filter(
        available_at__lte=now,
        status__in=(EditorialCampaign.Status.QUEUED, EditorialCampaign.Status.SENDING),
    )
    if campaign_id is not None:
        due_campaigns = due_campaigns.filter(pk=campaign_id)
    campaign_ids = list(due_campaigns.order_by("available_at", "pk").values_list("pk", flat=True)[:max_campaigns])
    from .editorial_mail import send_editorial_delivery

    for campaign_id in campaign_ids:
        with transaction.atomic(using=using):
            campaign = EditorialCampaign.objects.using(using).select_for_update().get(pk=campaign_id)
            if not campaign.audience_ready:
                eligible = NewsletterSubscriber.objects.using(using).filter(status=NewsletterSubscriber.Status.ACTIVE).filter(
                    Q(date_subscribed__isnull=True) | Q(date_subscribed__lte=campaign.created_at)
                ).values_list("pk", "email")
                eligible_rows = iter(eligible.iterator(chunk_size=1000))
                while batch := list(islice(eligible_rows, 1000)):
                    NewsletterDelivery.objects.using(using).bulk_create(
                        [NewsletterDelivery(campaign_id=campaign.pk, subscriber_id=pk, recipient_email=email) for pk, email in batch],
                        ignore_conflicts=True,
                        batch_size=1000,
                    )
                campaign.audience_ready = True
                campaign.started_at = campaign.started_at or now
                campaign.status = EditorialCampaign.Status.SENDING
                campaign.save(update_fields=("audience_ready", "started_at", "status"))
            # A process that died after claiming but before recording the SMTP outcome is ambiguous;
            # mark it failed and never resend automatically, avoiding duplicate messages.
            NewsletterDelivery.objects.using(using).filter(
                campaign=campaign, status=NewsletterDelivery.Status.SENDING,
                attempted_at__lt=now - STALE_DELIVERY_AFTER,
            ).update(status=NewsletterDelivery.Status.FAILED, last_error="Envoi interrompu; résultat SMTP inconnu, renvoi automatique désactivé.")

        claimed = []
        with transaction.atomic(using=using):
            deliveries = list(
                NewsletterDelivery.objects.using(using).select_for_update()
                .filter(campaign_id=campaign_id, status=NewsletterDelivery.Status.PENDING)
                .order_by("pk")[:batch_size]
            )
            for delivery in deliveries:
                if not delivery.subscriber_id or not NewsletterSubscriber.objects.using(using).filter(
                    pk=delivery.subscriber_id, status=NewsletterSubscriber.Status.ACTIVE
                ).exists():
                    delivery.status = NewsletterDelivery.Status.SKIPPED
                    delivery.last_error = "Abonnement inactif avant l’envoi."
                    delivery.save(update_fields=("status", "last_error"))
                    totals["skipped"] += 1
                    continue
                delivery.status = NewsletterDelivery.Status.SENDING
                delivery.attempts += 1
                delivery.attempted_at = now
                delivery.save(update_fields=("status", "attempts", "attempted_at"))
                claimed.append(delivery.pk)

        for delivery_id in claimed:
            delivery = NewsletterDelivery.objects.using(using).select_related("campaign", "subscriber").get(pk=delivery_id)
            if not delivery.subscriber_id or not NewsletterSubscriber.objects.using(using).filter(
                pk=delivery.subscriber_id, status=NewsletterSubscriber.Status.ACTIVE
            ).exists():
                NewsletterDelivery.objects.using(using).filter(pk=delivery_id).update(
                    status=NewsletterDelivery.Status.SKIPPED,
                    last_error="Abonnement inactif juste avant l’envoi.",
                )
                totals["skipped"] += 1
                continue
            try:
                success = send_editorial_delivery(delivery)
                error = "Le serveur mail n’a pas confirmé l’envoi." if not success else ""
            except Exception as exc:  # SMTP failures must not stop later recipients.
                logger.exception("Échec SMTP pour la notification éditoriale #%s", delivery_id)
                success = False
                error = f"{exc.__class__.__name__}: {str(exc)[:500]}"
            with transaction.atomic(using=using):
                locked = NewsletterDelivery.objects.using(using).select_for_update().get(pk=delivery_id)
                locked.status = NewsletterDelivery.Status.SENT if success else NewsletterDelivery.Status.FAILED
                locked.sent_at = timezone.now() if success else None
                locked.last_error = error
                locked.save(update_fields=("status", "sent_at", "last_error"))
            totals["sent" if success else "failed"] += 1

        with transaction.atomic(using=using):
            campaign = EditorialCampaign.objects.using(using).select_for_update().get(pk=campaign_id)
            _finish_campaign(campaign)
        totals["campaigns"] += 1
    return totals


def dispatch_editorial_campaign(campaign_id, using="default", batch_size=50):
    """Drain one campaign synchronously after the publication transaction commits."""
    for _ in range(10000):
        campaign = EditorialCampaign.objects.using(using).filter(pk=campaign_id).first()
        if not campaign or campaign.status not in (EditorialCampaign.Status.QUEUED, EditorialCampaign.Status.SENDING):
            return
        result = process_editorial_notifications(
            batch_size=batch_size,
            max_campaigns=1,
            using=using,
            campaign_id=campaign_id,
        )
        if result["deferred"] or not (result["sent"] or result["failed"] or result["skipped"]):
            return
    logger.error("Campagne newsletter #%s arrêtée après le nombre maximal de lots.", campaign_id)
