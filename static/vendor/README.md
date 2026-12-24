# Dépendances front-end auto-hébergées

Les pages chargent localement les versions verrouillées dans `package-lock.json` :

- Lucide 1.94.0 : `lucide-1.94.0.umd.js` (licence ISC)
- GSAP 3.15.1 et ScrollTrigger 3.15.1 (licence standard « no charge » de GSAP)
- Lenis 1.3.31 (licence MIT)

Les mentions de licence redistribuables sont conservées dans `licenses/`. Les polices restent servies par Google Fonts; elles nécessitent encore une connexion externe.

Pour mettre à jour une bibliothèque, changez sa version dans `package.json`, régénérez et vérifiez `package-lock.json`, exécutez `npm ci`, puis remplacez les fichiers versionnés ci-dessus par les distributions correspondantes avant de mettre à jour leurs références dans les templates. Vérifiez les licences de la version choisie et exécutez `collectstatic` pour vérifier les chemins de production.
