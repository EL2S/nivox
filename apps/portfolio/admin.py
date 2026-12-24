from django.contrib import admin

from .models import Project


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "media_type", "category", "display_order", "is_published", "published_at")
    list_filter = ("media_type", "category", "is_published")
    search_fields = ("title", "client_name", "excerpt")
    ordering = ("display_order", "-published_at", "-pk")
    prepopulated_fields = {"slug": ("title",)}
