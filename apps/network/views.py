import hashlib

from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Prefetch
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.audit import record_activity
from apps.core.views import panel_access_required

from .forms import (
    CompanyForm, CompanyMediaForm, CompanyOfferForm, InquiryFilterForm,
    InquiryUpdateForm, SectorForm, CommercialInquiryForm,
)
from .models import (
    Company, CompanyMedia, CompanyOffer, CommercialInquiry,
    CommercialInquiryEvent, Sector,
)


def public_companies():
    return Company.objects.filter(
        is_published=True,
        is_archived=False,
        sector__is_active=True,
        published_at__lte=timezone.now(),
    ).select_related("sector")


def _can_manage_network(user):
    return user.is_superuser or user.has_perm("network.manage_network")


def _can_manage_inquiries(user):
    return user.is_superuser or user.has_perm("network.manage_commercial_inquiries")


def _network_rate_key(request):
    source = request.META.get("REMOTE_ADDR", "unknown")
    digest = hashlib.sha256(source.encode("utf-8", "ignore")).hexdigest()
    return f"nivox-commercial-request:{digest}"


def _rate_limited(request):
    key = _network_rate_key(request)
    if cache.add(key, 1, timeout=3600):
        return False
    try:
        return cache.incr(key) > 8
    except ValueError:
        cache.set(key, 2, timeout=3600)
        return False


def company_list(request):
    queryset = public_companies()
    query = request.GET.get("q", "").strip()[:100]
    sector_slug = request.GET.get("secteur", "").strip()[:120]
    sector = Sector.objects.filter(slug=sector_slug, is_active=True).first() if sector_slug else None
    if query:
        queryset = queryset.filter(
            Q(name__icontains=query) | Q(summary__icontains=query)
            | Q(description__icontains=query) | Q(sector__name__icontains=query)
            | Q(offers__is_published=True, offers__name__icontains=query)
        ).distinct()
    if sector:
        queryset = queryset.filter(sector=sector)
    page_obj = Paginator(queryset, 9).get_page(request.GET.get("page"))
    return render(request, "network/company_list.html", {
        "companies": page_obj,
        "page_obj": page_obj,
        "sectors": Sector.objects.filter(is_active=True),
        "search_query": query,
        "current_sector": sector_slug if sector else "",
        "result_count": page_obj.paginator.count,
    })


def company_detail(request, slug):
    offers = CompanyOffer.objects.filter(is_published=True).order_by("display_order", "name")
    media = CompanyMedia.objects.filter(is_published=True).order_by("display_order", "pk")
    company = get_object_or_404(
        public_companies().prefetch_related(
            Prefetch("offers", queryset=offers),
            Prefetch("media", queryset=media),
        ),
        slug=slug,
    )
    form = CommercialInquiryForm(
        company=company,
        initial={"offer": request.GET.get("offre", "")},
    )
    if request.method == "POST":
        form = CommercialInquiryForm(request.POST, company=company)
        if form.is_valid():
            if form.cleaned_data.get("website"):
                return redirect("network:inquiry_thanks")
            if _rate_limited(request):
                form.add_error(None, "Trop de demandes depuis cette connexion. Réessayez plus tard.")
            else:
                _save_public_inquiry(request, form, company=company)
                return redirect("network:inquiry_thanks")
    return render(request, "network/company_detail.html", {"company": company, "inquiry_form": form})


@require_http_methods(["GET", "POST"])
def inquiry_create(request):
    company_slug = request.GET.get("entreprise", "").strip()[:220]
    company = public_companies().filter(slug=company_slug).first() if company_slug else None
    form = CommercialInquiryForm(company=company)
    if request.method == "POST":
        company_id = request.POST.get("company", "").strip()
        if company_id.isdigit():
            company = public_companies().filter(pk=company_id).first()
        form = CommercialInquiryForm(request.POST, company=company)
        if form.is_valid():
            if form.cleaned_data.get("website"):
                return redirect("network:inquiry_thanks")
            if _rate_limited(request):
                form.add_error(None, "Trop de demandes depuis cette connexion. Réessayez plus tard.")
            else:
                _save_public_inquiry(request, form, company=company)
                return redirect("network:inquiry_thanks")
    return render(request, "network/inquiry_form.html", {
        "form": form,
        "company": company,
        "companies": public_companies().order_by("name"),
    })


def _save_public_inquiry(request, form, company=None):
    data = form.cleaned_data
    now = timezone.now()
    with transaction.atomic():
        inquiry = CommercialInquiry.objects.create(
            full_name=data["full_name"].strip(),
            organization=data["organization"].strip(),
            email=data["email"],
            phone=data["phone"].strip(),
            company=company,
            company_name_snapshot=company.name if company else "",
            offer=data.get("offer"),
            product_or_service=data["product_or_service"].strip(),
            quantity=data["quantity"].strip(),
            location=data["location"].strip(),
            message=data["message"].strip(),
            privacy_consent=True,
            consented_at=now,
        )
        CommercialInquiryEvent.objects.create(
            inquiry=inquiry,
            new_status=inquiry.status,
            note="Demande reçue depuis le site NIVOX.",
        )
    return inquiry


def inquiry_thanks(request):
    return render(request, "network/inquiry_thanks.html")


def _panel_forbidden(request, permission):
    if request.user.is_superuser or request.user.has_perm(permission):
        return None
    return HttpResponseForbidden("Vous n’avez pas l’autorisation d’accéder à cette rubrique.")


@panel_access_required
def panel_company_list(request):
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    queryset = Company.objects.select_related("sector").annotate(
        offer_count=Count("offers", distinct=True)
    ).order_by("display_order", "name", "pk")
    query = request.GET.get("q", "").strip()[:100]
    sector_filter = request.GET.get("secteur", "").strip()
    status = request.GET.get("statut", "").strip()
    if query:
        queryset = queryset.filter(Q(name__icontains=query) | Q(sector__name__icontains=query))
    if sector_filter.isdigit():
        queryset = queryset.filter(sector_id=int(sector_filter))
    if status == "published":
        queryset = queryset.filter(is_published=True, is_archived=False)
    elif status == "draft":
        queryset = queryset.filter(is_published=False, is_archived=False)
    elif status == "archived":
        queryset = queryset.filter(is_archived=True)
    page_obj = Paginator(queryset, 20).get_page(request.GET.get("page"))
    stats = Company.objects.aggregate(
        total=Count("pk"), published=Count("pk", filter=Q(is_published=True, is_archived=False)),
        archived=Count("pk", filter=Q(is_archived=True)),
    )
    return render(request, "network/panel_company_list.html", {
        "companies": page_obj, "page_obj": page_obj, "stats": stats,
        "sectors": Sector.objects.all(), "query": query, "sector_filter": sector_filter,
        "status_filter": status, "active_content": "network", "can_manage_network": True,
    })


@panel_access_required
def panel_company_form(request, pk=None):
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    company = get_object_or_404(Company, pk=pk) if pk else None
    form = CompanyForm(request.POST or None, request.FILES or None, instance=company)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        record_activity(request, "network.company_saved", f"Entreprise du réseau enregistrée : #{item.pk}", item)
        messages.success(request, "La fiche entreprise a été enregistrée.")
        return redirect("network_panel:company_detail", pk=item.pk)
    return render(request, "network/panel_company_form.html", {
        "form": form, "company": company, "active_content": "network", "can_manage_network": True,
    })


@panel_access_required
def panel_company_detail(request, pk):
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    company = get_object_or_404(Company.objects.select_related("sector"), pk=pk)
    return render(request, "network/panel_company_detail.html", {
        "company": company,
        "offers": company.offers.all(),
        "media_items": company.media.all(),
        "active_content": "network", "can_manage_network": True,
    })


@panel_access_required
def panel_company_archive(request, pk):
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    company = get_object_or_404(Company, pk=pk)
    if request.method == "POST":
        company.is_archived = not company.is_archived
        company.save(update_fields=("is_archived", "updated_at"))
        record_activity(request, "network.company_archived" if company.is_archived else "network.company_restored", f"Statut d’archivage modifié pour l’entreprise #{company.pk}", company)
        messages.success(request, "L’entreprise a été archivée." if company.is_archived else "L’entreprise a été restaurée.")
    return redirect("network_panel:company_detail", pk=company.pk)


@panel_access_required
def panel_sector_list(request):
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    sectors = Sector.objects.annotate(company_count=Count("companies", distinct=True)).order_by(
        "display_order", "name", "pk"
    )
    page_obj = Paginator(sectors, 20).get_page(request.GET.get("page"))
    return render(request, "network/panel_sector_list.html", {
        "sectors": page_obj, "page_obj": page_obj,
        "active_content": "network", "can_manage_network": True,
    })


@panel_access_required
def panel_sector_form(request, pk=None):
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    sector = get_object_or_404(Sector, pk=pk) if pk else None
    form = SectorForm(request.POST or None, instance=sector)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        record_activity(request, "network.sector_saved", f"Secteur du réseau enregistré : #{item.pk}", item)
        messages.success(request, "Le secteur a été enregistré.")
        return redirect("network_panel:sectors")
    return render(request, "network/panel_sector_form.html", {
        "form": form, "sector": sector, "active_content": "network", "can_manage_network": True,
    })


@panel_access_required
@require_POST
def panel_sector_delete(request, pk):
    from django.db.models import ProtectedError
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    sector = get_object_or_404(Sector, pk=pk)
    try:
        sector.delete()
    except ProtectedError:
        messages.error(request, "Ce secteur est encore utilisé par une entreprise. Désactivez-le plutôt que de le supprimer.")
    else:
        record_activity(request, "network.sector_deleted", f"Secteur du réseau supprimé : #{pk}")
        messages.success(request, "Le secteur a été supprimé.")
    return redirect("network_panel:sectors")


@panel_access_required
def panel_offer_form(request, company_pk, pk=None):
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    company = get_object_or_404(Company, pk=company_pk)
    offer = get_object_or_404(company.offers, pk=pk) if pk else None
    form = CompanyOfferForm(request.POST or None, instance=offer)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.company = company
        item.save()
        record_activity(request, "network.offer_saved", f"Offre enregistrée : #{item.pk}", item)
        messages.success(request, "L’offre a été enregistrée.")
        return redirect("network_panel:company_detail", pk=company.pk)
    return render(request, "network/panel_offer_form.html", {
        "form": form, "company": company, "offer": offer,
        "active_content": "network", "can_manage_network": True,
    })


@panel_access_required
@require_POST
def panel_offer_delete(request, company_pk, pk):
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    company = get_object_or_404(Company, pk=company_pk)
    offer = get_object_or_404(company.offers, pk=pk)
    offer.delete()
    record_activity(request, "network.offer_deleted", f"Offre supprimée de l’entreprise #{company.pk}", company)
    messages.success(request, "L’offre a été supprimée.")
    return redirect("network_panel:company_detail", pk=company.pk)


@panel_access_required
def panel_media_form(request, company_pk, pk=None):
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    company = get_object_or_404(Company, pk=company_pk)
    media = get_object_or_404(company.media, pk=pk) if pk else None
    form = CompanyMediaForm(request.POST or None, request.FILES or None, instance=media)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.company = company
        item.full_clean()
        item.save()
        record_activity(request, "network.media_saved", f"Média enregistré pour l’entreprise #{company.pk}", company)
        messages.success(request, "Le média a été enregistré.")
        return redirect("network_panel:company_detail", pk=company.pk)
    return render(request, "network/panel_media_form.html", {
        "form": form, "company": company, "media": media,
        "active_content": "network", "can_manage_network": True,
    })


@panel_access_required
@require_POST
def panel_media_delete(request, company_pk, pk):
    denied = _panel_forbidden(request, "network.manage_network")
    if denied:
        return denied
    company = get_object_or_404(Company, pk=company_pk)
    media = get_object_or_404(company.media, pk=pk)
    for field_name in ("image", "video_file"):
        field = getattr(media, field_name)
        if field:
            field.delete(save=False)
    media.delete()
    record_activity(request, "network.media_deleted", f"Média supprimé de l’entreprise #{company.pk}", company)
    messages.success(request, "Le média a été supprimé.")
    return redirect("network_panel:company_detail", pk=company.pk)


@panel_access_required
def panel_inquiry_list(request):
    denied = _panel_forbidden(request, "network.manage_commercial_inquiries")
    if denied:
        return denied
    filters = InquiryFilterForm(request.GET or None)
    queryset = CommercialInquiry.objects.select_related("company", "offer", "assigned_to")
    if filters.is_valid():
        queryset = filters.filter_queryset(queryset)
    page_obj = Paginator(queryset, 25).get_page(request.GET.get("page"))
    stats = CommercialInquiry.objects.aggregate(
        total=Count("pk"), new=Count("pk", filter=Q(status=CommercialInquiry.Status.NEW)),
        active=Count("pk", filter=Q(status__in=(CommercialInquiry.Status.QUALIFYING, CommercialInquiry.Status.CONTACTING, CommercialInquiry.Status.PROPOSAL))),
        closed=Count("pk", filter=Q(status__in=(CommercialInquiry.Status.WON, CommercialInquiry.Status.LOST, CommercialInquiry.Status.CLOSED))),
    )
    return render(request, "network/panel_inquiry_list.html", {
        "inquiries": page_obj, "page_obj": page_obj, "filters": filters, "stats": stats,
        "active_content": "network_inquiries", "can_manage_inquiries": True,
    })


@panel_access_required
def panel_inquiry_detail(request, pk):
    denied = _panel_forbidden(request, "network.manage_commercial_inquiries")
    if denied:
        return denied
    inquiry = get_object_or_404(CommercialInquiry.objects.select_related("company", "offer", "assigned_to"), pk=pk)
    form = InquiryUpdateForm(request.POST or None, instance=inquiry)
    if request.method == "POST" and form.is_valid():
        # ModelForm validation writes cleaned values to its instance before save().
        # Read the persisted value first so the audit event records real transitions.
        old_status = CommercialInquiry.objects.values_list("status", flat=True).get(pk=inquiry.pk)
        note = form.cleaned_data.get("note", "").strip()
        updated = form.save()
        status_changed = old_status != updated.status
        if status_changed or note:
            CommercialInquiryEvent.objects.create(
                inquiry=updated, actor=request.user,
                previous_status=old_status if status_changed else "",
                new_status=updated.status if status_changed else "",
                note=note or (f"Statut modifié : {updated.get_status_display()}" if status_changed else ""),
            )
        record_activity(request, "network.inquiry_updated", f"Suivi de demande commerciale modifié : #{updated.pk}", updated)
        messages.success(request, "Le suivi commercial a été enregistré.")
        return redirect("network_panel:inquiry_detail", pk=updated.pk)
    return render(request, "network/panel_inquiry_detail.html", {
        "inquiry": inquiry, "form": form,
        "events": inquiry.events.select_related("actor"),
        "active_content": "network_inquiries", "can_manage_inquiries": True,
    })
