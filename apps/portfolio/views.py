from django.utils import timezone
from django.views.generic import DetailView, ListView

from .models import Project


def published_projects():
    return Project.objects.filter(is_published=True, published_at__lte=timezone.now())


class ProjectListView(ListView):
    template_name = "portfolio/liste.html"
    context_object_name = "projects"
    paginate_by = 9

    def get_queryset(self):
        return published_projects()


class ProjectDetailView(DetailView):
    template_name = "portfolio/detail.html"
    context_object_name = "project"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return published_projects()
