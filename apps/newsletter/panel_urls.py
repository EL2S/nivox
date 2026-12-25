from django.urls import path

from . import views

app_name = "newsletter_panel"

urlpatterns = [
    path("", views.panel_subscriber_list, name="list"),
    path("campagnes/", views.panel_campaign_list, name="campaigns"),
    path("campagnes/<int:pk>/relancer/", views.panel_campaign_retry, name="campaign_retry"),
    path("action/", views.panel_subscriber_action, name="action"),
    path("supprimer/<int:pk>/", views.panel_subscriber_delete, name="delete"),
    path("supprimer-selection/", views.panel_subscriber_bulk_delete, name="bulk_delete"),
]
