# Templates Django

Les templates partagés du projet vivent ici. Utiliser `partials/` pour les fragments réutilisés (navigation, pied de page, messages), et conserver les templates propres à une application dans `apps/<app>/templates/<app>/` afin d’éviter les collisions de noms lorsque le projet grandit.

Chaque template qui référence des assets doit commencer par `{% load static %}` et utiliser `{% static '...' %}`. Les vues et routes des applications sont encore des squelettes : ajouter un template seulement avec sa vue correspondante.
