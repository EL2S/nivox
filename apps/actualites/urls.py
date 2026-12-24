from django.urls import path

from . import views

app_name = "actualites"

urlpatterns = [
    path("", views.ArticleListView.as_view(), name="liste"),
    path("<slug:slug>/", views.ArticleDetailView.as_view(), name="detail"),
]
