from django.urls import path

from . import views

app_name = "newsletter"

urlpatterns = [
    path("abonnement/", views.subscribe, name="subscribe"),
    path("confirmer/<uuid:token>/", views.confirm_subscription, name="confirm"),
    path("desabonnement/<uuid:token>/", views.unsubscribe, name="unsubscribe"),
]
