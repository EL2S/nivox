from django.urls import path

from . import panel_views

app_name = "actualites_panel"

urlpatterns = [
    path("", panel_views.ArticleList.as_view(), name="list"),
    path("nouvelle/", panel_views.ArticleCreate.as_view(), name="create"),
    path("<int:pk>/modifier/", panel_views.ArticleUpdate.as_view(), name="update"),
    path("<int:pk>/supprimer/", panel_views.ArticleDelete.as_view(), name="delete"),
]
