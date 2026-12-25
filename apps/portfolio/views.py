from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.generic import DetailView, ListView
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django.views.decorators.vary import vary_on_cookie

from .likes import ensure_like_cookie, like_identity, set_like_cookie, with_like_state
from .models import Project, ProjectLike


def published_projects():
    return Project.objects.filter(
        is_published=True,
        published_at__lte=timezone.now(),
    ).order_by("-is_featured", "-published_at", "-created_at", "-pk")


@method_decorator(vary_on_cookie, name="dispatch")
class ProjectListView(ListView):
    template_name = "portfolio/liste.html"
    context_object_name = "projects"
    paginate_by = 9

    def get_queryset(self):
        return with_like_state(published_projects(), self.request)

    def render_to_response(self, context, **response_kwargs):
        response = super().render_to_response(context, **response_kwargs)
        return ensure_like_cookie(response, self.request)


@method_decorator(vary_on_cookie, name="dispatch")
class ProjectDetailView(DetailView):
    template_name = "portfolio/detail.html"
    context_object_name = "project"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return with_like_state(published_projects(), self.request)

    def render_to_response(self, context, **response_kwargs):
        response = super().render_to_response(context, **response_kwargs)
        return ensure_like_cookie(response, self.request)


@require_POST
@never_cache
def set_project_like(request, slug):
    """Set one viewer's like state idempotently; the browser never sets totals."""
    desired_state = request.POST.get("liked")
    if desired_state not in {"true", "false"}:
        return JsonResponse({"error": "État du like invalide."}, status=400)

    project = get_object_or_404(published_projects(), slug=slug)
    should_like = desired_state == "true"
    identity_key, user, cookie_value = like_identity(
        request,
        create_visitor=should_like,
    )
    likes = ProjectLike.objects.filter(project=project)

    if identity_key and should_like:
        ProjectLike.objects.get_or_create(
            project=project,
            identity_key=identity_key,
            defaults={"user": user},
        )
    elif identity_key:
        likes.filter(identity_key=identity_key).delete()

    response = JsonResponse({
        "liked": bool(identity_key and likes.filter(identity_key=identity_key).exists()),
        "count": likes.count(),
    })
    if cookie_value:
        set_like_cookie(response, request, cookie_value)
    return response
