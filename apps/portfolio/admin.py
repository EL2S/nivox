from django import forms
from django.contrib import admin
from django.db.models import Count

from .forms import ProjectForm
from .models import Project, ProjectLike


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    form = ProjectForm
    list_display = ("title", "media_type", "category", "display_order", "like_count", "is_published", "published_at")
    list_filter = ("media_type", "category", "is_published")
    search_fields = ("title", "client_name", "excerpt")
    ordering = ("display_order", "-published_at", "-pk")

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if obj is None:
            form.base_fields["display_order"].widget = forms.HiddenInput()
        return form

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_like_count=Count("likes", distinct=True))

    def get_ordering(self, request):
        return ("-_like_count", "display_order", "-published_at", "-pk")

    @admin.display(description="Likes", ordering="_like_count")
    def like_count(self, obj):
        return obj._like_count


@admin.register(ProjectLike)
class ProjectLikeAdmin(admin.ModelAdmin):
    list_display = ("project", "user", "created_at")
    list_filter = ("created_at", "project__media_type")
    search_fields = ("project__title", "identity_key", "user__username", "user__email")
    ordering = ("-created_at",)
    readonly_fields = ("project", "user", "identity_key", "created_at")

    def has_add_permission(self, request):
        return False
