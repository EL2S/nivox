from django.urls import path

from . import views

app_name = "portfolio"

urlpatterns = [
    path("", views.ProjectListView.as_view(), name="liste"),
    path("<slug:slug>/", views.ProjectDetailView.as_view(), name="detail"),
]
