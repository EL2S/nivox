from apps.actualites.models import Article
from apps.contacts.forms import ContactForm
from apps.portfolio.models import Project
from apps.portfolio.likes import with_like_state
from apps.network.models import Company
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone


SERVICES = [
    {
        "number": "01",
        "slug": "developpement",
        "title": "Développement & plateformes",
        "description": "Logiciels, licences, sites, applications mobiles, e-commerce et gestion documentaire sécurisée.",
        "icon": "code-xml",
        "intro": "Des outils numériques conçus pour simplifier vos usages et accompagner le développement de votre activité.",
        "offerings": ["Sites web et plateformes", "Applications mobiles", "Solutions e-commerce", "Logiciels et licences", "Gestion documentaire sécurisée"],
    },
    {
        "number": "02",
        "slug": "infrastructures",
        "title": "Infrastructures & sécurité",
        "description": "Conseil, audit, cloud, hébergement, cybersécurité, systèmes et réseaux.",
        "icon": "shield-check",
        "intro": "Des fondations fiables pour vos outils, vos données et les échanges qui font fonctionner votre organisation.",
        "offerings": ["Conseil et audit", "Cloud et hébergement", "Cybersécurité", "Systèmes informatiques", "Réseaux"],
    },
    {
        "number": "03",
        "slug": "ia-data-formation",
        "title": "IA, data & formation",
        "description": "Intelligence artificielle, automatisation, analyse des données et formation numérique.",
        "icon": "brain-circuit",
        "intro": "Mieux exploiter les données et les outils numériques, tout en développant les compétences de vos équipes.",
        "offerings": ["Intelligence artificielle", "Automatisation", "Analyse des données", "Formation numérique"],
    },
    {
        "number": "04",
        "slug": "communication-creation",
        "title": "Communication & création",
        "description": "Identité visuelle, design, marketing digital et contenus graphiques ou audiovisuels.",
        "icon": "pen-tool",
        "intro": "Une expression de marque cohérente pour rendre votre communication plus claire, reconnaissable et utile.",
        "offerings": ["Identité visuelle", "Design graphique", "Marketing digital", "Contenus graphiques", "Contenus audiovisuels"],
    },
]


def homepage_context(request, contact_form=None):
    published_projects = with_like_state(
        Project.objects.filter(
            is_published=True,
            published_at__lte=timezone.now(),
        ).order_by("-is_featured", "-published_at", "-created_at", "-pk"),
        request,
    )
    return {
        "services": SERVICES,
        "projects": published_projects[:3],
        "hero_projects": published_projects.order_by(
            Case(
                When(media_type=Project.MediaType.IMAGE, then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            ),
            "display_order",
            "-published_at",
            "-pk",
        ),
        "articles": Article.objects.filter(is_published=True, published_at__lte=timezone.now())[:3],
        "network_companies": Company.objects.filter(
            is_featured=True, is_published=True, is_archived=False,
            published_at__lte=timezone.now(), sector__is_active=True,
        ).select_related("sector").order_by("display_order", "name")[:3],
        "contact_form": contact_form or ContactForm(),
    }
