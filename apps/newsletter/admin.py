from django.contrib import admin, messages
from django.utils import timezone

from .models import EditorialCampaign, NewsletterDelivery, NewsletterSubscriber


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ("email", "status", "date_subscribed", "date_unsubscribed", "created_at")
    list_filter = ("status", "date_subscribed", "date_unsubscribed")
    search_fields = ("email",)
    ordering = ("-created_at", "-pk")
    readonly_fields = ("token", "created_at", "updated_at")
    actions = ("unsubscribe_selected",)

    @admin.action(description="Désabonner les personnes sélectionnées")
    def unsubscribe_selected(self, request, queryset):
        now = timezone.now()
        updated = queryset.filter(status=NewsletterSubscriber.Status.ACTIVE).update(
            status=NewsletterSubscriber.Status.UNSUBSCRIBED,
            date_unsubscribed=now,
            updated_at=now,
        )
        self.message_user(request, f"{updated} abonnement(s) actif(s) désabonné(s).", messages.SUCCESS)


class NewsletterDeliveryInline(admin.TabularInline):
    model = NewsletterDelivery
    extra = 0
    can_delete = False
    fields = ("recipient_email", "status", "attempts", "attempted_at", "sent_at", "last_error")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(EditorialCampaign)
class EditorialCampaignAdmin(admin.ModelAdmin):
    list_display = ("content_title", "content_kind", "status", "recipient_count", "sent_count", "failed_count", "created_at")
    list_filter = ("status", "content_kind", "created_at")
    search_fields = ("content_title", "summary", "last_error")
    ordering = ("-created_at", "-pk")
    readonly_fields = tuple(field.name for field in EditorialCampaign._meta.fields)
    inlines = (NewsletterDeliveryInline,)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(NewsletterDelivery)
class NewsletterDeliveryAdmin(admin.ModelAdmin):
    list_display = ("campaign", "recipient_email", "status", "attempts", "attempted_at", "sent_at")
    list_filter = ("status", "attempted_at", "sent_at")
    search_fields = ("recipient_email", "campaign__content_title")
    readonly_fields = tuple(field.name for field in NewsletterDelivery._meta.fields)
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
