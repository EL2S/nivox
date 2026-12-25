from django.urls import path

from . import views

app_name = "network_panel"

urlpatterns = [
    path("", views.panel_company_list, name="companies"),
    path("entreprises/nouvelle/", views.panel_company_form, name="company_create"),
    path("entreprises/<int:pk>/", views.panel_company_detail, name="company_detail"),
    path("entreprises/<int:pk>/modifier/", views.panel_company_form, name="company_update"),
    path("entreprises/<int:pk>/archiver/", views.panel_company_archive, name="company_archive"),
    path("secteurs/", views.panel_sector_list, name="sectors"),
    path("secteurs/nouveau/", views.panel_sector_form, name="sector_create"),
    path("secteurs/<int:pk>/modifier/", views.panel_sector_form, name="sector_update"),
    path("secteurs/<int:pk>/supprimer/", views.panel_sector_delete, name="sector_delete"),
    path("entreprises/<int:company_pk>/offres/nouvelle/", views.panel_offer_form, name="offer_create"),
    path("entreprises/<int:company_pk>/offres/<int:pk>/modifier/", views.panel_offer_form, name="offer_update"),
    path("entreprises/<int:company_pk>/offres/<int:pk>/supprimer/", views.panel_offer_delete, name="offer_delete"),
    path("entreprises/<int:company_pk>/medias/nouveau/", views.panel_media_form, name="media_create"),
    path("entreprises/<int:company_pk>/medias/<int:pk>/modifier/", views.panel_media_form, name="media_update"),
    path("entreprises/<int:company_pk>/medias/<int:pk>/supprimer/", views.panel_media_delete, name="media_delete"),
    path("demandes/", views.panel_inquiry_list, name="inquiries"),
    path("demandes/<int:pk>/", views.panel_inquiry_detail, name="inquiry_detail"),
]
