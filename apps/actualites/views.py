from django.utils import timezone
from django.views.generic import DetailView, ListView

from .models import Article


def published_articles():
    return Article.objects.filter(is_published=True, published_at__lte=timezone.now())


class ArticleListView(ListView):
    template_name = "actualites/liste.html"
    context_object_name = "articles"
    paginate_by = 9

    def get_queryset(self):
        return published_articles()


class ArticleDetailView(DetailView):
    template_name = "actualites/detail.html"
    context_object_name = "article"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return published_articles()
