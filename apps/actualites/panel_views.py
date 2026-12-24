from django.urls import reverse_lazy

from apps.core.content_views import (
    PanelContentCreateView,
    PanelContentDeleteView,
    PanelContentListView,
    PanelContentUpdateView,
)
from .forms import ArticleForm
from .models import Article


class ArticleList(PanelContentListView):
    permission_required = "actualites.view_article"
    model = Article
    resource_singular = "actualité"
    resource_label = "Actualités"
    active_content = "actualites"
    list_url_name = "actualites_panel:list"
    create_url_name = "actualites_panel:create"
    edit_url_name = "actualites_panel:update"
    delete_url_name = "actualites_panel:delete"


class ArticleCreate(PanelContentCreateView):
    permission_required = "actualites.add_article"
    model = Article
    resource_singular = "actualité"
    form_class = ArticleForm
    resource_label = "Actualité"
    active_content = "actualites"
    list_url_name = "actualites_panel:list"
    form_help = "Les actualités non publiées restent visibles uniquement dans le panel."
    success_url = reverse_lazy("actualites_panel:list")


class ArticleUpdate(PanelContentUpdateView):
    permission_required = "actualites.change_article"
    model = Article
    resource_singular = "actualité"
    form_class = ArticleForm
    resource_label = "Actualité"
    active_content = "actualites"
    list_url_name = "actualites_panel:list"
    form_help = "Les modifications sont visibles publiquement si cette actualité est publiée."
    success_url = reverse_lazy("actualites_panel:list")


class ArticleDelete(PanelContentDeleteView):
    permission_required = "actualites.delete_article"
    model = Article
    resource_singular = "actualité"
    resource_label = "Actualité"
    active_content = "actualites"
    list_url_name = "actualites_panel:list"
    success_url = reverse_lazy("actualites_panel:list")
