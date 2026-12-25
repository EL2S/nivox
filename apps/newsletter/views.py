import hashlib
import uuid

from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.audit import record_activity
from apps.core.views import panel_access_required

from .forms import NewsletterSubscriptionForm
from .mail import email_delivery_configured, send_subscription_confirmation
from .models import EditorialCampaign, NewsletterDelivery, NewsletterSubscriber


def _rate_limit_key(request):
    address = request.META.get("REMOTE_ADDR", "unknown")
    digest = hashlib.sha256(address.encode("utf-8", "ignore")).hexdigest()
    return f"nivox-newsletter-signup:{digest}"


def _signup_is_rate_limited(request):
    key = _rate_limit_key(request)
    if cache.add(key, 1, timeout=3600):
        return False
    try:
        return cache.incr(key) > 10
    except ValueError:
        cache.set(key, 2, timeout=3600)
        return False


def _newsletter_redirect():
    return redirect(f"{reverse('pages:accueil')}#newsletter")


@require_POST
def subscribe(request):
    form = NewsletterSubscriptionForm(request.POST)
    if request.POST.get("website", "").strip():
        return _newsletter_redirect()
    if _signup_is_rate_limited(request):
        messages.error(
            request,
            "Trop de tentatives depuis cette connexion. Réessayez un peu plus tard.",
            extra_tags="newsletter",
        )
        return _newsletter_redirect()
    if not form.is_valid():
        error = next(iter(form.errors.values()))[0] if form.errors else "Vérifiez votre adresse e-mail."
        messages.error(request, error, extra_tags="newsletter")
        return _newsletter_redirect()

    email = form.cleaned_data["email"]
    double_opt_in = email_delivery_configured()
    now = timezone.now()
    try:
        with transaction.atomic():
            subscriber, created = NewsletterSubscriber.objects.get_or_create(
                email=email,
                defaults={
                    "status": (
                        NewsletterSubscriber.Status.PENDING
                        if double_opt_in else NewsletterSubscriber.Status.ACTIVE
                    ),
                    "date_subscribed": None if double_opt_in else now,
                },
            )
            if not created and subscriber.status == NewsletterSubscriber.Status.ACTIVE:
                messages.info(request, "Cette adresse est déjà inscrite à la newsletter NIVOX.", extra_tags="newsletter")
                return _newsletter_redirect()

            if not created and subscriber.status == NewsletterSubscriber.Status.UNSUBSCRIBED:
                subscriber.token = uuid.uuid4()
                subscriber.status = (
                    NewsletterSubscriber.Status.PENDING
                    if double_opt_in else NewsletterSubscriber.Status.ACTIVE
                )
                subscriber.date_subscribed = None if double_opt_in else now
                if not double_opt_in:
                    subscriber.date_unsubscribed = None
                subscriber.save(update_fields=(
                    "token", "status", "date_subscribed", "date_unsubscribed", "updated_at"
                ))

            should_send_confirmation = double_opt_in and subscriber.status == NewsletterSubscriber.Status.PENDING
            if not double_opt_in and subscriber.status == NewsletterSubscriber.Status.PENDING:
                subscriber.activate()
    except IntegrityError:
        # get_or_create normally handles competing inserts; this protects backends
        # with stricter transaction behaviour without leaking database errors.
        subscriber = NewsletterSubscriber.objects.filter(email=email).first()
        if subscriber and subscriber.status == NewsletterSubscriber.Status.ACTIVE:
            messages.info(request, "Cette adresse est déjà inscrite à la newsletter NIVOX.", extra_tags="newsletter")
            return _newsletter_redirect()
        messages.error(request, "L’inscription n’a pas pu être enregistrée. Réessayez plus tard.", extra_tags="newsletter")
        return _newsletter_redirect()
    except Exception:
        messages.error(request, "Un problème technique a empêché l’enregistrement de votre inscription.", extra_tags="newsletter")
        return _newsletter_redirect()

    if should_send_confirmation:
        if send_subscription_confirmation(request, subscriber):
            messages.success(request, "Un e-mail de confirmation vient de vous être envoyé. Votre inscription sera active après confirmation.", extra_tags="newsletter")
        else:
            messages.error(request, "Votre demande est enregistrée en attente, mais l’e-mail de confirmation n’a pas pu être envoyé. Réessayez plus tard.", extra_tags="newsletter")
        return _newsletter_redirect()

    if not created and subscriber.status == NewsletterSubscriber.Status.ACTIVE:
        text = "Votre inscription à la newsletter NIVOX a été réactivée."
    else:
        text = "Votre inscription à la newsletter NIVOX est enregistrée."
    messages.success(request, text, extra_tags="newsletter")
    return _newsletter_redirect()


@require_http_methods(["GET", "POST"])
def confirm_subscription(request, token):
    subscriber = get_object_or_404(NewsletterSubscriber, token=token)
    if request.method == "POST":
        if subscriber.status == NewsletterSubscriber.Status.PENDING:
            subscriber.activate()
            return render(request, "newsletter/public_action.html", {
                "page_title": "Votre inscription est confirmée.",
                "page_copy": "Vous recevrez les actualités et conseils NIVOX à l’adresse que vous avez indiquée.",
            })
        if subscriber.status == NewsletterSubscriber.Status.ACTIVE:
            return render(request, "newsletter/public_action.html", {
                "page_title": "Votre inscription est déjà confirmée.",
                "page_copy": "Cette adresse reçoit déjà les actualités NIVOX.",
            })
        return render(request, "newsletter/public_action.html", {
            "page_title": "Ce lien n’est plus actif.",
            "page_copy": "Cette adresse a été désabonnée. Vous pouvez vous inscrire à nouveau depuis le site.",
        })
    return render(request, "newsletter/public_action.html", {
        "page_title": "Confirmez votre inscription.",
        "page_copy": "Confirmez que vous souhaitez recevoir par e-mail les actualités, conseils et nouveautés NIVOX.",
        "action_url": request.path,
        "button_label": "Confirmer mon inscription",
    })


@csrf_exempt
@require_http_methods(["GET", "POST"])
def unsubscribe(request, token):
    subscriber = get_object_or_404(NewsletterSubscriber, token=token)
    if request.method == "POST":
        if subscriber.status == NewsletterSubscriber.Status.ACTIVE:
            subscriber.unsubscribe()
            result = "unsubscribed"
        elif subscriber.status == NewsletterSubscriber.Status.UNSUBSCRIBED:
            result = "already_unsubscribed"
        else:
            result = "pending"
        content = {
            "unsubscribed": ("Votre désabonnement est enregistré.", "Vous ne recevrez plus les newsletters NIVOX à cette adresse."),
            "already_unsubscribed": ("Cette adresse est déjà désabonnée.", "Aucun autre changement n’a été effectué."),
            "pending": ("Confirmez d’abord votre inscription.", "Une demande non confirmée ne reçoit aucune newsletter."),
        }
        title, copy = content[result]
        return render(request, "newsletter/public_action.html", {
            "page_title": title,
            "page_copy": copy,
        })
    return render(request, "newsletter/public_action.html", {
        "page_title": "Se désabonner de la newsletter.",
        "page_copy": "Confirmez votre choix pour ne plus recevoir les actualités NIVOX à cette adresse.",
        "action_url": request.path,
        "button_label": "Confirmer le désabonnement",
    })


@panel_access_required
def panel_subscriber_list(request):
    if not (request.user.is_superuser or request.user.has_perm("newsletter.manage_newsletter")):
        return HttpResponseForbidden("Vous n’avez pas l’autorisation de gérer la newsletter.")

    queryset = NewsletterSubscriber.objects.all()
    search = request.GET.get("q", "").strip()[:100]
    status_filter = request.GET.get("status", "").strip()
    if search:
        queryset = queryset.filter(email__icontains=search)
    if status_filter in NewsletterSubscriber.Status.values:
        queryset = queryset.filter(status=status_filter)

    page_obj = Paginator(queryset, 25).get_page(request.GET.get("page"))
    counts = NewsletterSubscriber.objects.aggregate(
        total=Count("pk"),
        active=Count("pk", filter=Q(status=NewsletterSubscriber.Status.ACTIVE)),
        pending=Count("pk", filter=Q(status=NewsletterSubscriber.Status.PENDING)),
        unsubscribed=Count("pk", filter=Q(status=NewsletterSubscriber.Status.UNSUBSCRIBED)),
    )
    return render(request, "newsletter/panel_list.html", {
        "subscribers": page_obj,
        "page_obj": page_obj,
        "counts": counts,
        "search_query": search,
        "status_filter": status_filter,
        "status_choices": NewsletterSubscriber.Status.choices,
        "active_content": "newsletter",
        "can_manage_newsletter": True,
    })


@panel_access_required
def panel_campaign_list(request):
    if not (request.user.is_superuser or request.user.has_perm("newsletter.manage_newsletter")):
        return HttpResponseForbidden("Vous n’avez pas l’autorisation de gérer la newsletter.")
    page_obj = Paginator(EditorialCampaign.objects.select_related("content_type"), 25).get_page(request.GET.get("page"))
    return render(request, "newsletter/panel_campaign_list.html", {
        "campaigns": page_obj,
        "page_obj": page_obj,
        "active_content": "newsletter",
        "can_manage_newsletter": True,
    })


@require_POST
@panel_access_required
def panel_campaign_retry(request, pk):
    if not (request.user.is_superuser or request.user.has_perm("newsletter.manage_newsletter")):
        return HttpResponseForbidden("Vous n’avez pas l’autorisation de gérer la newsletter.")
    campaign = get_object_or_404(EditorialCampaign, pk=pk)
    if campaign.status not in (
        EditorialCampaign.Status.QUEUED,
        EditorialCampaign.Status.SENDING,
        EditorialCampaign.Status.PARTIAL,
        EditorialCampaign.Status.FAILED,
    ):
        messages.info(request, "Cette campagne ne nécessite pas de nouvelle tentative.")
        return redirect("newsletter_panel:campaigns")
    campaign.deliveries.filter(status=NewsletterDelivery.Status.FAILED).update(
        status=NewsletterDelivery.Status.PENDING,
        last_error="",
    )
    campaign.status = EditorialCampaign.Status.SENDING if campaign.audience_ready else EditorialCampaign.Status.QUEUED
    campaign.finished_at = None
    campaign.last_error = ""
    campaign.save(update_fields=("status", "finished_at", "last_error"))
    from .editorial_delivery import dispatch_editorial_campaign
    dispatch_editorial_campaign(campaign.pk, using=campaign._state.db or "default")
    campaign.refresh_from_db()
    if campaign.failed_count:
        messages.warning(request, f"Nouvelle tentative terminée : {campaign.failed_count} e-mail(s) en échec.")
    elif campaign.status == EditorialCampaign.Status.QUEUED:
        messages.error(request, "Le SMTP est indisponible dans le processus Django. Vérifiez le WSGI puis réessayez.")
    else:
        messages.success(request, "La nouvelle tentative de la campagne est terminée.")
    return redirect("newsletter_panel:campaigns")


@require_POST
@panel_access_required
def panel_subscriber_action(request):
    if not (request.user.is_superuser or request.user.has_perm("newsletter.manage_newsletter")):
        return HttpResponseForbidden("Vous n’avez pas l’autorisation de gérer la newsletter.")
    selected_ids = request.POST.getlist("selected")
    action = request.POST.get("action", "")
    subscribers = NewsletterSubscriber.objects.filter(pk__in=selected_ids)
    if not subscribers.exists():
        messages.error(request, "Sélectionnez au moins un abonné.")
        return redirect("newsletter_panel:list")
    if action == "unsubscribe":
        now = timezone.now()
        updated = subscribers.filter(status=NewsletterSubscriber.Status.ACTIVE).update(
            status=NewsletterSubscriber.Status.UNSUBSCRIBED,
            date_unsubscribed=now,
            updated_at=now,
        )
        record_activity(request, "newsletter.bulk_unsubscribed", f"Abonnés désabonnés : {updated}")
        messages.success(request, f"{updated} abonnement(s) actif(s) désabonné(s).")
        return redirect("newsletter_panel:list")
    if action == "delete":
        return render(request, "newsletter/panel_delete_confirm.html", {
            "subscribers": subscribers,
            "selected_ids": [str(pk) for pk in subscribers.values_list("pk", flat=True)],
            "active_content": "newsletter",
            "bulk_delete": True,
            "delete_url": reverse("newsletter_panel:bulk_delete"),
        })
    messages.error(request, "Choisissez une action valide.")
    return redirect("newsletter_panel:list")


@panel_access_required
def panel_subscriber_delete(request, pk):
    if not (request.user.is_superuser or request.user.has_perm("newsletter.manage_newsletter")):
        return HttpResponseForbidden("Vous n’avez pas l’autorisation de gérer la newsletter.")
    subscriber = get_object_or_404(NewsletterSubscriber, pk=pk)
    if request.method == "POST":
        subscriber.delete()
        record_activity(request, "newsletter.deleted", "Un abonné a été supprimé définitivement.")
        messages.success(request, "L’adresse a été supprimée définitivement.")
        return redirect("newsletter_panel:list")
    return render(request, "newsletter/panel_delete_confirm.html", {
        "subscribers": [subscriber],
        "selected_ids": [str(subscriber.pk)],
        "active_content": "newsletter",
        "bulk_delete": False,
        "delete_url": reverse("newsletter_panel:delete", args=[subscriber.pk]),
    })


@require_POST
@panel_access_required
def panel_subscriber_bulk_delete(request):
    if not (request.user.is_superuser or request.user.has_perm("newsletter.manage_newsletter")):
        return HttpResponseForbidden("Vous n’avez pas l’autorisation de gérer la newsletter.")
    ids = request.POST.getlist("selected")
    if not ids:
        messages.error(request, "Aucune adresse sélectionnée.")
        return redirect("newsletter_panel:list")
    queryset = NewsletterSubscriber.objects.filter(pk__in=ids)
    removed = queryset.count()
    queryset.delete()
    record_activity(request, "newsletter.bulk_deleted", f"Abonnés supprimés : {removed}")
    messages.success(request, f"{removed} adresse(s) supprimée(s) définitivement.")
    return redirect("newsletter_panel:list")
