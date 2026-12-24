from django.urls import path

from apps.contacts import views as contact_views
from . import views

app_name = "core"

urlpatterns = [
    path("", views.PanelLoginView.as_view(), name="panel_login"),
    path("tableau-de-bord/", views.panel_dashboard, name="panel_dashboard"),
    path("utilisateurs/", views.panel_users, name="panel_users"),
    path("utilisateurs/nouveau/", views.panel_user_create, name="panel_user_create"),
    path("utilisateurs/<int:pk>/modifier/", views.panel_user_update, name="panel_user_update"),
    path("utilisateurs/<int:pk>/supprimer/", views.panel_user_delete, name="panel_user_delete"),
    path("utilisateurs/<int:pk>/statut/", views.panel_user_toggle, name="panel_user_toggle"),
    path("parametres/coordonnees/", views.panel_settings, name="panel_settings"),
    path("demandes-contact/", contact_views.panel_contact_list, name="panel_contacts"),
    path("demandes-contact/<int:pk>/", contact_views.panel_contact_detail, name="panel_contact_detail"),
    path("demandes-contact/<int:pk>/supprimer/", contact_views.panel_contact_delete, name="panel_contact_delete"),
    path("historique/", views.panel_activity, name="panel_activity"),
    path("deconnexion/", views.panel_logout, name="panel_logout"),
]
