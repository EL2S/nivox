from django.urls import reverse_lazy
from django.db.models import Count

from apps.core.content_views import (
    PanelContentCreateView,
    PanelContentDeleteView,
    PanelContentListView,
    PanelContentUpdateView,
)
from .forms import ProjectForm
from .models import Project


class ProjectList(PanelContentListView):
    permission_required = "portfolio.view_project"
    model = Project
    resource_singular = "réalisation"
    resource_label = "Réalisations"
    active_content = "realisations"
    list_url_name = "portfolio_panel:list"
    create_url_name = "portfolio_panel:create"
    edit_url_name = "portfolio_panel:update"
    delete_url_name = "portfolio_panel:delete"

    def get_queryset(self):
        queryset = super().get_queryset().annotate(
            likes_count=Count("likes", distinct=True),
        )
        if self.request.GET.get("tri") == "likes":
            return queryset.order_by("-likes_count", "-published_at", "-pk")
        return queryset.order_by("display_order", "-is_featured", "-published_at", "-created_at")


class ProjectCreate(PanelContentCreateView):
    permission_required = "portfolio.add_project"
    model = Project
    resource_singular = "réalisation"
    form_class = ProjectForm
    resource_label = "Réalisation"
    active_content = "realisations"
    list_url_name = "portfolio_panel:list"
    form_help = "Les réalisations publiées alimentent la vitrine du Hero selon leur ordre. Ajoutez une couverture à chaque contenu ; pour une vidéo, choisissez un fichier MP4/WebM ou un lien YouTube/Vimeo."
    success_url = reverse_lazy("portfolio_panel:list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["auto_order"] = True
        return kwargs


class ProjectUpdate(PanelContentUpdateView):
    permission_required = "portfolio.change_project"
    model = Project
    resource_singular = "réalisation"
    form_class = ProjectForm
    resource_label = "Réalisation"
    active_content = "realisations"
    list_url_name = "portfolio_panel:list"
    form_help = "Les modifications sont visibles dans la vitrine si cette réalisation est publiée. L’ordre d’affichage règle sa position dans l’iPhone du Hero."
    success_url = reverse_lazy("portfolio_panel:list")


class ProjectDelete(PanelContentDeleteView):
    permission_required = "portfolio.delete_project"
    model = Project
    resource_singular = "réalisation"
    resource_label = "Réalisation"
    active_content = "realisations"
    list_url_name = "portfolio_panel:list"
    success_url = reverse_lazy("portfolio_panel:list")
