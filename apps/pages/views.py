from django.shortcuts import render

from .context import SERVICES, homepage_context


def accueil(request):
    """Page d'accueil publique de NIVOX."""
    return render(request, "pages/accueil.html", homepage_context())


def a_propos(request):
    """Présentation institutionnelle de NIVOX."""
    return render(request, "pages/a_propos.html")


def services(request):
    """Présentation des domaines d'expertise de NIVOX."""
    return render(request, "pages/services.html", {"services": SERVICES})
