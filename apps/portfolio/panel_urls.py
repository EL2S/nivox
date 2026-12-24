from django.urls import path

from . import panel_views

app_name = "portfolio_panel"

urlpatterns = [
    path("", panel_views.ProjectList.as_view(), name="list"),
    path("nouveau/", panel_views.ProjectCreate.as_view(), name="create"),
    path("<int:pk>/modifier/", panel_views.ProjectUpdate.as_view(), name="update"),
    path("<int:pk>/supprimer/", panel_views.ProjectDelete.as_view(), name="delete"),
]
