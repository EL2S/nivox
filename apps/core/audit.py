from apps.core.models import ActivityLog


def record_activity(request, action, description, obj=None):
    ActivityLog.objects.create(
        actor=request.user if request.user.is_authenticated else None,
        action=action,
        object_type=obj._meta.label if obj is not None else "",
        object_id=str(obj.pk) if obj is not None and obj.pk else "",
        description=description[:255],
    )
