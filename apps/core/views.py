from django.contrib import messages
from django.contrib.auth import get_user_model, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.db.models import Count, Q
from django.core.paginator import Paginator
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.actualites.models import Article
from apps.contacts.models import ContactMessage
from apps.portfolio.models import Project
from apps.newsletter.models import NewsletterSubscriber
from apps.network.models import Company, CommercialInquiry
from apps.core.audit import record_activity
from apps.core.forms import (
    SiteSettingsForm, UserCreateForm, UserListFilterForm, UserUpdateForm,
    protect_last_superuser,
)
from apps.core.models import ActivityLog, SiteSettings

def panel_access_required(view_func):
    from functools import wraps
    from django.contrib.auth.views import redirect_to_login

    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated:
            return redirect_to_login(request.get_full_path(), reverse("core:panel_login"))
        permitted = user.is_active and user.is_staff and (
            user.is_superuser or user.has_perm("core.view_panel_dashboard")
        )
        if not permitted:
            return HttpResponseForbidden("Votre compte n’a pas de rôle actif pour accéder au panel.")
        return view_func(request, *args, **kwargs)
    return wrapped


staff_member_required = panel_access_required


class PanelAuthenticationForm(AuthenticationForm):
    """Authentication limited to staff accounts, with a generic error."""

    error_messages = {
        "invalid_login": "Identifiants invalides ou accès au panel non autorisé.",
        "inactive": "Ce compte est désactivé.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Nom d’utilisateur"
        self.fields["username"].widget.attrs.update(
            {"class": "panel-input", "autocomplete": "username", "placeholder": "Votre nom d’utilisateur"}
        )
        self.fields["password"].label = "Mot de passe"
        self.fields["password"].widget.attrs.update(
            {"class": "panel-input", "autocomplete": "current-password", "placeholder": "Votre mot de passe"}
        )

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff:
            raise self.get_invalid_login_error()


class PanelLoginView(LoginView):
    template_name = "core/connexion.html"
    authentication_form = PanelAuthenticationForm
    redirect_authenticated_user = False

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.is_staff:
            return redirect("core:panel_dashboard")
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse("core:panel_dashboard")


@staff_member_required
def panel_dashboard(request):
    now = timezone.now()
    can_projects = request.user.is_superuser or request.user.has_perm("portfolio.view_project")
    can_articles = request.user.is_superuser or request.user.has_perm("actualites.view_article")
    project_stats = Project.objects.aggregate(
        total=Count("pk"),
        published=Count("pk", filter=Q(is_published=True, published_at__lte=now)),
    ) if can_projects else {"total": 0, "published": 0}
    article_stats = Article.objects.aggregate(
        total=Count("pk"),
        published=Count("pk", filter=Q(is_published=True, published_at__lte=now)),
    ) if can_articles else {"total": 0, "published": 0}
    project_stats["offline"] = project_stats["total"] - project_stats["published"]
    article_stats["offline"] = article_stats["total"] - article_stats["published"]
    contact_stats = ContactMessage.objects.aggregate(
        total=Count("pk"), new=Count("pk", filter=Q(status=ContactMessage.Status.NEW)),
    ) if request.user.is_superuser or request.user.has_perm("contacts.manage_contact_messages") else {"total": 0, "new": 0}
    can_manage_newsletter = request.user.is_superuser or request.user.has_perm("newsletter.manage_newsletter")
    newsletter_stats = NewsletterSubscriber.objects.aggregate(
        total=Count("pk"),
        active=Count("pk", filter=Q(status=NewsletterSubscriber.Status.ACTIVE)),
    ) if can_manage_newsletter else {"total": 0, "active": 0}
    can_manage_network = request.user.is_superuser or request.user.has_perm("network.manage_network")
    can_manage_inquiries = request.user.is_superuser or request.user.has_perm("network.manage_commercial_inquiries")
    network_stats = Company.objects.aggregate(
        total=Count("pk"), published=Count("pk", filter=Q(is_published=True, is_archived=False)),
    ) if can_manage_network else {"total": 0, "published": 0}
    inquiry_stats = CommercialInquiry.objects.aggregate(
        total=Count("pk"), new=Count("pk", filter=Q(status=CommercialInquiry.Status.NEW)),
    ) if can_manage_inquiries else {"total": 0, "new": 0}

    recent_items = []
    if can_projects:
        recent_projects = Project.objects.only(
            "pk", "title", "is_published", "published_at", "updated_at"
        ).order_by("-updated_at")[:5]
        for item in recent_projects:
            recent_items.append({
                "title": item.title,
                "kind": "Réalisation",
                "status": _content_status(item, now),
                "updated_at": item.updated_at,
                "edit_url": reverse("portfolio_panel:update", args=[item.pk]) if request.user.is_superuser or request.user.has_perm("portfolio.change_project") else reverse("portfolio_panel:list"),
                "can_edit": request.user.is_superuser or request.user.has_perm("portfolio.change_project"),
            })
    if can_articles:
        recent_articles = Article.objects.only(
            "pk", "title", "is_published", "published_at", "updated_at"
        ).order_by("-updated_at")[:5]
        for item in recent_articles:
            recent_items.append({
                "title": item.title,
                "kind": "Actualité",
                "status": _content_status(item, now),
                "updated_at": item.updated_at,
                "edit_url": reverse("actualites_panel:update", args=[item.pk]) if request.user.is_superuser or request.user.has_perm("actualites.change_article") else reverse("actualites_panel:list"),
                "can_edit": request.user.is_superuser or request.user.has_perm("actualites.change_article"),
            })
    recent_items.sort(key=lambda item: item["updated_at"], reverse=True)

    context = {
        "display_name": request.user.get_short_name() or request.user.username,
        "today": now,
        "project_stats": project_stats,
        "article_stats": article_stats,
        "contact_stats": contact_stats,
        "newsletter_stats": newsletter_stats,
        "network_stats": network_stats,
        "inquiry_stats": inquiry_stats,
        "recent_items": recent_items[:7],
        "can_manage_users": request.user.is_superuser,
        "can_manage_settings": request.user.is_superuser or request.user.has_perm("core.manage_site_settings"),
        "can_manage_projects": request.user.is_superuser or request.user.has_perm("portfolio.view_project"),
        "can_manage_articles": can_articles,
        "can_manage_contacts": request.user.is_superuser or request.user.has_perm("contacts.manage_contact_messages"),
        "can_manage_newsletter": can_manage_newsletter,
        "can_manage_network": can_manage_network,
        "can_manage_inquiries": can_manage_inquiries,
        "can_manage_content": can_projects or can_articles,
        "can_add_project": request.user.is_superuser or request.user.has_perm("portfolio.add_project"),
        "can_add_article": request.user.is_superuser or request.user.has_perm("actualites.add_article"),
    }
    return render(request, "core/tableau_de_bord.html", context)



@panel_access_required
def panel_users(request):
    if not request.user.is_superuser:
        return HttpResponseForbidden("Réservé au Super Administrateur.")
    User = get_user_model()
    filters = UserListFilterForm(request.GET or None)
    users = User.objects.filter(is_staff=True).prefetch_related("groups").order_by("last_name", "first_name", "username")
    if filters.is_valid():
        users = filters.filter_queryset(users)
    page_obj = Paginator(users, 25).get_page(request.GET.get("page"))
    return render(request, "core/user_list.html", {"users": page_obj, "page_obj": page_obj, "filters": filters, "active_content": "users", "can_manage_users": True})


@panel_access_required
def panel_user_create(request):
    if not request.user.is_superuser:
        return HttpResponseForbidden("Réservé au Super Administrateur.")
    form = UserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        record_activity(request, "user.created", f"Compte créé : {user.username}", user)
        messages.success(request, f"Le compte {user.username} a été créé.")
        return redirect("core:panel_users")
    return render(request, "core/user_form.html", {"form": form, "page_action": "Créer un compte", "active_content": "users"})


@transaction.atomic
@panel_access_required
def panel_user_update(request, pk):
    if not request.user.is_superuser:
        return HttpResponseForbidden("Réservé au Super Administrateur.")
    User = get_user_model()
    if request.method == "POST":
        list(User.objects.select_for_update().filter(is_superuser=True, is_active=True).values_list("pk", flat=True))
    target = User.objects.prefetch_related("groups").filter(pk=pk, is_staff=True).first()
    if target is None:
        return redirect("core:panel_users")
    form = UserUpdateForm(request.POST or None, instance=target)
    form.current_actor_pk = request.user.pk
    if request.method == "POST" and form.is_valid():
        try:
            protect_last_superuser(request.user, target, form.cleaned_data.get("is_active"))
        except ValidationError as exc:
            form.add_error("is_active", exc)
        if not form.errors:
            old_groups = set(target.groups.values_list("name", flat=True))
            password_reset = bool(form.cleaned_data.get("new_password"))
            user = form.save()
            new_groups = set(user.groups.values_list("name", flat=True))
            record_activity(request, "user.updated", f"Compte modifié : {user.username}", user)
            if target.is_active != user.is_active:
                action = "user.activated" if user.is_active else "user.deactivated"
                record_activity(request, action, f"Compte {'activé' if user.is_active else 'désactivé'} : {user.username}", user)
            if old_groups != new_groups:
                record_activity(request, "user.roles_changed", f"Rôles modifiés : {user.username}", user)
            if password_reset:
                record_activity(request, "user.password_reset", f"Mot de passe réinitialisé : {user.username}", user)
            messages.success(request, f"Le compte {user.username} a été mis à jour.")
            return redirect("core:panel_users")
    return render(request, "core/user_form.html", {"form": form, "page_action": "Modifier un compte", "active_content": "users", "target_user": target})


@require_POST
@panel_access_required
def panel_user_toggle(request, pk):
    if not request.user.is_superuser:
        return HttpResponseForbidden("Réservé au Super Administrateur.")
    User = get_user_model()
    with transaction.atomic():
        list(User.objects.select_for_update().filter(is_superuser=True, is_active=True).values_list("pk", flat=True))
        target = User.objects.select_for_update().filter(pk=pk).first()
        if target is None:
            return redirect("core:panel_users")
        new_status = not target.is_active
        try:
            protect_last_superuser(request.user, target, new_status)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
            return redirect("core:panel_users")
        target.is_active = new_status
        target.save(update_fields=["is_active"])
        action = "user.activated" if new_status else "user.deactivated"
        record_activity(request, action, f"Compte {'activé' if new_status else 'désactivé'} : {target.username}", target)
    messages.success(request, f"Le compte {target.username} a été {'activé' if new_status else 'désactivé'}.")
    return redirect("core:panel_users")


@panel_access_required
def panel_user_delete(request, pk):
    if not request.user.is_superuser:
        return HttpResponseForbidden("Réservé au Super Administrateur.")
    User = get_user_model()
    target = User.objects.filter(pk=pk, is_staff=True).first()
    if target is None:
        messages.error(request, "Ce compte est introuvable.")
        return redirect("core:panel_users")
    if target.pk == request.user.pk:
        messages.error(request, "Vous ne pouvez pas supprimer votre propre compte.")
        return redirect("core:panel_users")
    if request.method == "POST":
        try:
            protect_last_superuser(request.user, target, False)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
            return redirect("core:panel_users")
        username = target.username
        record_activity(request, "user.deleted", f"Compte supprimé : {username}", target)
        target.delete()
        messages.success(request, f"Le compte {username} a été supprimé.")
        return redirect("core:panel_users")
    return render(request, "core/confirm_delete.html", {
        "page_title": "Supprimer un compte", "object_label": target.get_full_name() or target.username,
        "object_detail": target.username, "list_url": reverse("core:panel_users"),
        "active_content": "users",
    })


@panel_access_required
def panel_settings(request):
    if not (request.user.is_superuser or request.user.has_perm("core.manage_site_settings")):
        return HttpResponseForbidden("Vous n’avez pas l’autorisation de modifier les coordonnées.")
    settings_obj = SiteSettings.objects.filter(pk=1).first() or SiteSettings(pk=1)
    form = SiteSettingsForm(request.POST or None, instance=settings_obj)
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        saved.pk = 1
        saved.save()
        from django.core.cache import cache
        cache.delete("nivox_site_settings")
        record_activity(request, "settings.contacts_updated", "Coordonnées et contacts NIVOX modifiés", saved)
        messages.success(request, "Les coordonnées de NIVOX ont été enregistrées.")
        return redirect("core:panel_settings")
    return render(request, "core/settings_form.html", {"form": form, "active_content": "settings", "can_manage_settings": True})


@panel_access_required
def panel_activity(request):
    if not request.user.is_superuser:
        return HttpResponseForbidden("Réservé au Super Administrateur.")
    return render(request, "core/activity_list.html", {"activities": ActivityLog.objects.select_related("actor")[:100], "active_content": "activity", "can_manage_users": True})

def _content_status(item, now):
    if not item.is_published:
        return "Brouillon"
    if item.published_at and item.published_at > now:
        return "Programmé"
    return "Publié" if item.published_at else "À publier"


@require_POST
@login_required(login_url="core:panel_login")
def panel_logout(request):
    logout(request)
    return redirect("core:panel_login")
