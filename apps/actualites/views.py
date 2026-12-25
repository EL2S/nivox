from django.db import models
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
        queryset = published_articles()
        self.search_query = self.request.GET.get("q", "").strip()[:100]
        self.category_filter = self.request.GET.get("category", "").strip()
        valid_categories = {value for value, _ in Article.Category.choices}
        if self.category_filter not in valid_categories:
            self.category_filter = ""
        if self.search_query:
            queryset = queryset.filter(
                models.Q(title__icontains=self.search_query)
                | models.Q(excerpt__icontains=self.search_query)
                | models.Q(body__icontains=self.search_query)
            )
        if self.category_filter:
            queryset = queryset.filter(category=self.category_filter)
        self.featured_article = queryset.filter(is_featured=True).first()
        if self.featured_article:
            queryset = queryset.exclude(pk=self.featured_article.pk)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        featured_article = getattr(self, "featured_article", None)
        page_obj = context.get("page_obj")
        context.update({
            "featured_article": featured_article if not page_obj or page_obj.number == 1 else None,
            "category_choices": Article.Category.choices,
            "current_category": getattr(self, "category_filter", ""),
            "search_query": getattr(self, "search_query", ""),
        })
        context["result_count"] = (
            context["paginator"].count + bool(featured_article)
            if context.get("paginator") else int(bool(context["featured_article"]))
        )
        return context


class ArticleDetailView(DetailView):
    template_name = "actualites/detail.html"
    context_object_name = "article"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return published_articles()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        article = context["article"]
        context["related_articles"] = published_articles().filter(
            category=article.category,
        ).exclude(pk=article.pk)[:3]
        return context
