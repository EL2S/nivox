from django.contrib import admin, messages
from django.utils import timezone

from .models import NewsletterSubscriber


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
