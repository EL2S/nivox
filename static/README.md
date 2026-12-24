# Ressources statiques

Les fichiers servis par Django sont rangés par type :

- `css/` : styles globaux puis feuilles par page ou composant ;
- `js/` : scripts d’interface en modules autonomes ;
- `images/` : logos, illustrations et images décoratives optimisées ;
- `fonts/` : polices locales avec leurs licences ;
- `vendor/` : dépendances front-end tierces versionnées, si nécessaire.

Référencer ces fichiers dans les templates avec `{% load static %}` et `{% static 'css/...' %}`. Ne pas y placer les médias téléversés (ils vont dans `MEDIA_ROOT`) ni les fichiers collectés par `collectstatic` (`STATIC_ROOT`).
