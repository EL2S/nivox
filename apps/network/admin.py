from django.contrib import admin

from .models import (
    Company, CompanyMedia, CompanyOffer, CommercialInquiry,
    CommercialInquiryEvent, Sector,
)


class CompanyOfferInline(admin.TabularInline):
    model = CompanyOffer
    extra = 0
    fields = ("name", "kind", "category", "display_order", "is_published")


class CompanyMediaInline(admin.TabularInline):
    model = CompanyMedia
    extra = 0
    fields = ("title", "kind", "image", "video_file", "video_url", "display_order", "is_published")


@admin.register(Sector)
class SectorAdmin(admin.ModelAdmin):
    list_display = ("name", "display_order", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("display_order", "name")


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "sector", "relationship_type", "is_published", "is_archived", "is_featured", "updated_at")
    list_filter = ("sector", "relationship_type", "is_published", "is_archived", "is_featured")
    search_fields = ("name", "summary", "description", "internal_contact_name", "internal_contact_email")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("published_at", "created_at", "updated_at")
    inlines = (CompanyOfferInline, CompanyMediaInline)
    fieldsets = (
        ("Présentation", {"fields": ("name", "slug", "sector", "summary", "description", "history", "activities", "logo", "cover", "cover_alt")}),
        ("Coordonnées publiques", {"fields": ("city", "country", "public_email", "public_phone", "website")}),
        ("Relation et suivi internes", {"fields": ("relationship_type", "relationship_is_public", "internal_contact_name", "internal_contact_email", "internal_contact_phone", "internal_notes")}),
        ("Publication", {"fields": ("display_order", "is_featured", "is_published", "is_archived", "published_at", "created_at", "updated_at")}),
    )


@admin.register(CompanyOffer)
class CompanyOfferAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "kind", "display_order", "is_published")
    list_filter = ("kind", "is_published", "company__sector")
    search_fields = ("name", "summary", "company__name")
    autocomplete_fields = ("company",)


@admin.register(CompanyMedia)
class CompanyMediaAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "kind", "display_order", "is_published")
    list_filter = ("kind", "is_published", "company__sector")
    search_fields = ("title", "company__name")
    autocomplete_fields = ("company",)


class CommercialInquiryEventInline(admin.TabularInline):
    model = CommercialInquiryEvent
    extra = 0
    can_delete = False
    readonly_fields = ("actor", "previous_status", "new_status", "note", "created_at")
    fields = readonly_fields


@admin.register(CommercialInquiry)
class CommercialInquiryAdmin(admin.ModelAdmin):
    list_display = ("full_name", "company_name_snapshot", "product_or_service", "status", "assigned_to", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("full_name", "email", "organization", "company_name_snapshot", "product_or_service")
    readonly_fields = ("company_name_snapshot", "privacy_consent", "consented_at", "created_at", "updated_at")
    autocomplete_fields = ("company", "offer", "assigned_to")
    inlines = (CommercialInquiryEventInline,)


@admin.register(CommercialInquiryEvent)
class CommercialInquiryEventAdmin(admin.ModelAdmin):
    list_display = ("inquiry", "actor", "previous_status", "new_status", "created_at")
    list_filter = ("created_at",)
    search_fields = ("inquiry__full_name", "note")
    readonly_fields = ("inquiry", "actor", "previous_status", "new_status", "note", "created_at")
