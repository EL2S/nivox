import logging
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.core.mail import EmailMessage, send_mail
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
from django.contrib.auth.views import redirect_to_login
from django.views.decorators.http import require_POST

from apps.pages.context import homepage_context
from apps.portfolio.likes import ensure_like_cookie
from apps.core.audit import record_activity
from apps.core.models import SiteSettings

from .forms import ContactForm, ContactMessageFilterForm, ContactMessageStatusForm
from .models import ContactMessage


logger = logging.getLogger(__name__)


def panel_contacts_access_required(view_func):
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated:
            return redirect_to_login(request.get_full_path(), reverse("core:panel_login"))
        if not user.is_active or not user.is_staff or not (
            user.is_superuser or user.has_perm("core.view_panel_dashboard")
        ):
            return HttpResponseForbidden("Votre compte n’a pas de rôle actif pour accéder au panel.")
        return view_func(request, *args, **kwargs)
    return wrapped


@require_POST
def envoyer(request):
    if request.POST.get("website", "").strip():
        return redirect(f"{reverse('pages:accueil')}#contact")

    form = ContactForm(request.POST)
    if not form.is_valid():
        response = render(
            request,
            "pages/accueil.html",
            homepage_context(request=request, contact_form=form),
            status=400,
        )
        return ensure_like_cookie(response, request)

    contact_message = form.save(commit=False)
    contact_message.save()

    site_settings = SiteSettings.objects.filter(pk=1).first()
    general_email = (site_settings.email_general if site_settings else "") or getattr(settings, "CONTACT_RECIPIENT_EMAIL", "")
    commercial_email = (site_settings.email_commercial if site_settings else "")
    support_email = (site_settings.email_support if site_settings else "")
    recipient = {
        ContactMessage.Subject.WEBSITE: commercial_email,
        ContactMessage.Subject.COMMUNICATION: commercial_email,
        ContactMessage.Subject.INFRASTRUCTURE: support_email,
        ContactMessage.Subject.DATA: support_email,
        ContactMessage.Subject.OTHER: general_email,
    }.get(contact_message.subject) or general_email
    sender = getattr(settings, "DEFAULT_FROM_EMAIL", "")
    notification_sent = False
    email_backend = getattr(settings, "EMAIL_BACKEND", "")
    mail_ready = bool(sender) and (
        email_backend == "django.core.mail.backends.console.EmailBackend"
        or bool(getattr(settings, "EMAIL_HOST", ""))
    )
    if recipient and mail_ready:
        try:
            notification = EmailMessage(
                subject=f"Nouveau message NIVOX — {contact_message.get_subject_display()}",
                body=(
                    f"Nom : {contact_message.name}\n"
                    f"E-mail : {contact_message.email}\n"
                    f"Organisation : {contact_message.organization or 'Non précisée'}\n"
                    f"Téléphone : {contact_message.phone or 'Non précisé'}\n\n"
                    f"{contact_message.message}"
                ),
                from_email=sender,
                to=[recipient],
                reply_to=[contact_message.email],
            )
            notification_sent = notification.send(fail_silently=False) > 0
        except Exception:
            # Keep the database record if the mail server is temporarily unavailable.
            logger.exception("Unable to send contact notification for message %s", contact_message.pk)

    acknowledgement_sent = False
    if mail_ready:
        try:
            acknowledgement_sent = send_mail(
                subject="Nous avons bien reçu votre demande — NIVOX",
                message=(
                    f"Bonjour {contact_message.name},\n\n"
                    "Nous avons bien reçu votre demande concernant : "
                    f"{contact_message.get_subject_display()}.\n"
                    "L’équipe NIVOX en prendra connaissance et vous répondra à cette adresse.\n\n"
                    "Rappel de votre message :\n"
                    f"{contact_message.message}\n\n"
                    "À bientôt,\nL’équipe NIVOX"
                ),
                from_email=sender,
                recipient_list=[contact_message.email],
                fail_silently=False,
            ) > 0
        except Exception:
            logger.exception("Unable to send contact acknowledgement for message %s", contact_message.pk)

    success_message = (
        "Merci, votre demande a été transmise à l’équipe NIVOX. Nous vous répondrons dès que possible."
        if notification_sent
        else "Merci, votre demande a bien été enregistrée."
    )
    messages.success(request, success_message)
    return redirect(f"{reverse('pages:accueil')}#contact")


def _can_manage_contacts(user):
    return user.is_superuser or user.has_perm("contacts.manage_contact_messages")


@panel_contacts_access_required
def panel_contact_list(request):
    if not _can_manage_contacts(request.user):
        return HttpResponseForbidden("Vous n’avez pas l’autorisation de consulter les demandes de contact.")
    filters = ContactMessageFilterForm(request.GET or None)
    queryset = ContactMessage.objects.all()
    if filters.is_valid():
        queryset = filters.filter_queryset(queryset)
    page_obj = Paginator(queryset, 25).get_page(request.GET.get("page"))
    status_counts = ContactMessage.objects.aggregate(
        total=Count("pk"),
        new=Count("pk", filter=Q(status=ContactMessage.Status.NEW)),
        in_progress=Count("pk", filter=Q(status=ContactMessage.Status.IN_PROGRESS)),
    )
    return render(request, "core/contact_list.html", {
        "messages_list": page_obj,
        "page_obj": page_obj,
        "filters": filters,
        "status_counts": status_counts,
        "active_content": "contacts",
        "can_manage_contacts": True,
    })


@panel_contacts_access_required
def panel_contact_detail(request, pk):
    if not _can_manage_contacts(request.user):
        return HttpResponseForbidden("Vous n’avez pas l’autorisation de consulter les demandes de contact.")
    contact_message = ContactMessage.objects.filter(pk=pk).first()
    if contact_message is None:
        return redirect("core:panel_contacts")
    form = ContactMessageStatusForm(request.POST or None, instance=contact_message)
    if request.method == "POST" and form.is_valid():
        updated = form.save()
        record_activity(request, "contact.status_updated", f"Statut de la demande de contact modifié (demande #{updated.pk})", updated)
        messages.success(request, "Le suivi de la demande a été mis à jour.")
        return redirect("core:panel_contact_detail", pk=updated.pk)
    return render(request, "core/contact_detail.html", {
        "contact_message": contact_message,
        "form": form,
        "active_content": "contacts",
        "can_manage_contacts": True,
    })


@panel_contacts_access_required
def panel_contact_delete(request, pk):
    if not _can_manage_contacts(request.user):
        return HttpResponseForbidden("Vous n’avez pas l’autorisation de supprimer les demandes de contact.")
    contact_message = ContactMessage.objects.filter(pk=pk).first()
    if contact_message is None:
        messages.error(request, "Cette demande est introuvable.")
        return redirect("core:panel_contacts")
    if request.method == "POST":
        record_activity(request, "contact.deleted", f"Demande de contact supprimée : {contact_message.name} (#{contact_message.pk})", contact_message)
        contact_message.delete()
        messages.success(request, "La demande de contact a été supprimée.")
        return redirect("core:panel_contacts")
    return render(request, "core/confirm_delete.html", {
        "page_title": "Supprimer une demande", "object_label": contact_message.name,
        "object_detail": contact_message.email, "list_url": reverse("core:panel_contacts"),
        "active_content": "contacts",
    })
