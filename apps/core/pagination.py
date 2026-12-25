"""Shared, bounded pagination helpers for public content lists."""

from django.core.paginator import Paginator
from django.http import QueryDict


class ResilientPaginationMixin:
    """Use Django's server-side paginator and fall back on invalid page input."""

    def paginate_queryset(self, queryset, page_size):
        paginator = self.get_paginator(
            queryset,
            page_size,
            orphans=self.get_paginate_orphans(),
            allow_empty_first_page=self.get_allow_empty(),
        )
        page_obj = paginator.get_page(self.request.GET.get(self.page_kwarg, 1))
        return paginator, page_obj, page_obj.object_list, page_obj.has_other_pages()


def pagination_context(request, page_obj, item_label, preserved_params=None):
    """Return a short page range and GET parameters that preserve active filters."""
    if preserved_params is None:
        query = request.GET.copy()
        query.pop("page", None)
    else:
        query = QueryDict("", mutable=True)
        query.update({key: value for key, value in preserved_params.items() if value})
    paginator = page_obj.paginator
    return {
        "range_start": page_obj.start_index(),
        "range_end": page_obj.end_index(),
        "pagination_items": paginator.get_elided_page_range(
            page_obj.number,
            on_each_side=1,
            on_ends=1,
        ),
        "pagination_ellipsis": Paginator.ELLIPSIS,
        "pagination_query": query.urlencode(),
        "item_label": item_label,
    }
