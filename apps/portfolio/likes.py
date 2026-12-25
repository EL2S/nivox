"""Stable, pseudonymous identity and query helpers for portfolio likes."""

import uuid

from django.conf import settings
from django.core import signing
from django.db.models import BooleanField, Count, Exists, OuterRef, Value

from .models import ProjectLike

LIKE_COOKIE_NAME = "nivox_like_visitor"
LIKE_COOKIE_AGE = 60 * 60 * 24 * 365
LIKE_COOKIE_SALT = "portfolio.project-like.visitor.v1"


def like_identity(request, create_visitor=False):
    """Return (identity key, user, cookie value) for this request."""
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        return f"user:{user.pk}", user, None

    cookie_value = request.COOKIES.get(LIKE_COOKIE_NAME)
    if cookie_value:
        try:
            visitor_id = uuid.UUID(signing.loads(
                cookie_value,
                salt=LIKE_COOKIE_SALT,
                max_age=LIKE_COOKIE_AGE,
            ))
            return f"visitor:{visitor_id.hex}", None, None
        except (signing.BadSignature, ValueError, TypeError):
            pass

    if not create_visitor:
        return None, None, None

    visitor_id = uuid.uuid4()
    signed_value = signing.dumps(visitor_id.hex, salt=LIKE_COOKIE_SALT)
    return f"visitor:{visitor_id.hex}", None, signed_value


def with_like_state(queryset, request):
    """Annotate a Project queryset with real counts and this viewer's state."""
    identity_key, _, _ = like_identity(request)
    queryset = queryset.annotate(likes_count=Count("likes", distinct=True))
    if identity_key is None:
        return queryset.annotate(viewer_liked=Value(False, output_field=BooleanField()))

    viewer_likes = ProjectLike.objects.filter(
        project_id=OuterRef("pk"),
        identity_key=identity_key,
    )
    return queryset.annotate(viewer_liked=Exists(viewer_likes))


def set_like_cookie(response, request, signed_value):
    response.set_cookie(
        LIKE_COOKIE_NAME,
        signed_value,
        max_age=LIKE_COOKIE_AGE,
        httponly=True,
        secure=not settings.DEBUG or request.is_secure(),
        samesite="Lax",
        path="/",
    )
    return response


def ensure_like_cookie(response, request):
    """Seed an anonymous identity before visitors can open parallel like controls."""
    _, _, signed_value = like_identity(request, create_visitor=True)
    if signed_value:
        set_like_cookie(response, request, signed_value)
    return response
