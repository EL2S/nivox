from django.urls import path

from . import views

app_name = "network"

urlpatterns = [
    path("", views.company_list, name="companies"),
    path("demande/", views.inquiry_create, name="inquiry_create"),
    path("demande/merci/", views.inquiry_thanks, name="inquiry_thanks"),
    path("<slug:slug>/demande/", views.company_detail, name="company_inquiry"),
    path("<slug:slug>/", views.company_detail, name="company_detail"),
]
