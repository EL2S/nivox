from django.shortcuts import render
from django.views.decorators.vary import vary_on_cookie

from apps.portfolio.likes import ensure_like_cookie
from .context import SERVICES, homepage_context


@vary_on_cookie
def accueil(request):
    """Page d'accueil publique de NIVOX."""
    response = render(request, "pages/accueil.html", homepage_context(request=request))
    return ensure_like_cookie(response, request)


def a_propos(request):
    """Présentation institutionnelle de NIVOX."""
    return render(request, "pages/a_propos.html")


def services(request):
    """Présentation des domaines d'expertise de NIVOX."""
    return render(request, "pages/services.html", {"services": SERVICES})
