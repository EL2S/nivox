# NIVOX

NIVOX est un site vitrine Django avec un panneau privé pour gérer les réalisations, les actualités, les demandes de contact, les rôles et les coordonnées publiques.

## Prérequis

- Python 3.11 ou plus récent (le projet est vérifié avec Python 3.13)
- MySQL 8 ou MariaDB compatible, et les bibliothèques de développement MySQL nécessaires à `mysqlclient`
- Node.js pour lancer les tests JavaScript, et npm pour mettre à jour les dépendances front-end. GSAP, Lenis et Lucide sont déjà fournis localement dans `static/vendor/`; les polices Google Fonts restent chargées depuis un service externe.

## Installation locale

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Créez une base MySQL et un compte applicatif dédié, puis renseignez `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` et `DB_PORT` dans `.env`. Définissez aussi une clé locale `DJANGO_SECRET_KEY` et les hôtes autorisés.

Les variables `.env` ne sont pas chargées automatiquement par Django. Exportez-les dans le shell ou configurez-les dans l’environnement du serveur. Exemple minimal pour la session courante :

```bash
export DJANGO_ENV=development
export DJANGO_DEBUG=1
export DJANGO_SECRET_KEY='clé-locale-longue-et-aleatoire'
export DJANGO_ALLOWED_HOSTS='127.0.0.1,localhost'
export DB_NAME=nivox_db DB_USER=nivox DB_PASSWORD='mot-de-passe-local' DB_HOST=127.0.0.1 DB_PORT=3306
```

Puis :

```bash
python manage.py migrate
python manage.py setup_nivox_roles
python manage.py create_nivox_superadmin admin admin@example.com
python manage.py runserver
```

Le mot de passe initial du super administrateur est demandé de manière interactive et n’est pas passé en argument de commande.

## Tests et contrôles

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
npm run test:js
```

Les tests Django utilisent la base définie dans `config/settings.py`. Configurez une base de test dédiée (`DB_TEST_NAME`) et un utilisateur MySQL qui peut la créer et la supprimer. N’exécutez pas la suite contre une base contenant des données réelles. Les tests JavaScript du moteur de présentation utilisent le runner intégré à Node.js.

## Contenus et demandes

- Les réalisations et actualités sont enregistrées en brouillon, puis rendues publiques lorsqu’elles sont publiées avec une date de publication atteinte.
- Une réalisation requiert une image de couverture. Le type vidéo accepte un fichier MP4/WebM (100 Mo maximum) ou un lien YouTube/Vimeo HTTPS; une image de couverture reste nécessaire pour la vignette.
- Les demandes du formulaire public sont enregistrées dans `ContactMessage` et apparaissent dans le panneau pour un compte ayant le rôle de gestion des demandes.
- Les notifications et accusés de réception dépendent de `DEFAULT_FROM_EMAIL`, `EMAIL_*` et des adresses configurées dans le panneau. En développement, le backend console écrit les messages dans la sortie du serveur.
- Les nouvelles actualités, réalisations et fiches d’entreprise publiques créent une campagne newsletter unique. Seuls les abonnés actifs à la date de publication sont ciblés. Les e-mails sont envoyés individuellement avec une version HTML et texte, et les désabonnements sont revérifiés juste avant chaque envoi.
- Configurez `PUBLIC_SITE_URL` avec l’URL HTTPS publique du site. L’historique est visible dans **Panel → Newsletter → Historique des envois**; les tentatives et erreurs sont également consultables dans l’administration Django.
- L’envoi ne se fait pas pendant l’enregistrement d’un contenu. Sur PythonAnywhere, configurez une **Scheduled task** récurrente (par exemple toutes les 5 minutes) pour exécuter `python manage.py send_editorial_notifications --batch-size 50` depuis le projet et son environnement virtuel. Chaque passage traite au plus 50 destinataires par campagne; les échecs SMTP sont retentés jusqu’à trois tentatives. Les messages dont le résultat SMTP est ambigu après une interruption ne sont pas renvoyés automatiquement afin d’éviter un doublon.
- Les médias téléversés se trouvent sous `MEDIA_ROOT`. En production, configurez un stockage/serveur média adapté et des sauvegardes; Django ne sert les médias automatiquement qu’en mode debug.

## Réseau professionnel

- Le catalogue public est accessible à `/reseau/`. Une fiche publique est accessible à `/reseau/<adresse-de-la-fiche>/`.
- Le panel propose « Réseau » pour les entreprises, secteurs, offres, médias et publications, ainsi que « Demandes réseau » pour qualifier les demandes commerciales.
- Après migration, exécutez `python manage.py setup_nivox_roles`, puis attribuez le rôle **Responsable du réseau professionnel** dans la gestion des utilisateurs. Le rôle donne accès aux fiches et aux demandes commerciales.
- Une entreprise n’apparaît publiquement que si elle est publiée, non archivée et rattachée à un secteur actif. Cochez « Mettre en avant sur l’accueil » pour l’afficher dans la sélection de la page d’accueil.
- Les logos, couvertures et photographies sont limités à 8 Mo et validés comme images. Les vidéos téléversées sont limitées à 100 Mo, au format MP4 ou WebM; les liens acceptés sont des URL HTTPS YouTube/Vimeo.
- Les demandes sont enregistrées dans la base et suivies dans le panel, avec statut, responsable, notes internes et historique. Elles ne déclenchent pas d’e-mail automatique; l’équipe NIVOX peut répondre depuis la fiche de demande.

## Configuration de production

Définissez explicitement `DJANGO_ENV=production`, `DJANGO_DEBUG=0`, une `DJANGO_SECRET_KEY` aléatoire et privée, `DJANGO_ALLOWED_HOSTS`, les paramètres MySQL, les origines CSRF HTTPS et les paramètres SMTP. Ne copiez jamais de vraie valeur dans `.env.example`.

La configuration de production active les cookies Secure, la redirection HTTPS et HSTS. L’inclusion des sous-domaines et le preload HSTS sont désactivés par défaut : ne les activez qu’après avoir confirmé que chaque sous-domaine est servi en HTTPS et que cette politique est voulue pour le domaine entier. `check --deploy` signalera W005/W021 tant que ces options restent désactivées. Décidez explicitement de W005 avant publication; le preload W021 est optionnel et ne doit être activé que si le domaine respecte les conditions de la liste preload. Si le HTTPS est terminé par un proxy, configurez la transmission du protocole et `DJANGO_SECURE_PROXY_SSL_HEADER=1` uniquement lorsque le proxy de confiance supprime puis définit lui-même l’en-tête correspondant. Vérifiez le déploiement avec :

```bash
python manage.py check --deploy
python manage.py migrate --check
python manage.py collectstatic --noinput
```

Publiez les fichiers de `STATIC_ROOT` avec un serveur statique/CDN et gardez les médias utilisateur dans un stockage sauvegardé. Ne rendez pas `MEDIA_ROOT` exécutable. Utilisez un compte MySQL limité à cette base et activez sauvegardes/restauration vérifiées, rotation des secrets, journalisation et surveillance des erreurs.

Après chaque déploiement, redémarrez les workers Django, vérifiez le site public et le panneau, puis testez un envoi de demande avec des adresses de test. N’utilisez pas de vrais messages de clients pour valider un déploiement.

## Publication Git

Le dépôt Git de NIVOX doit avoir ce dossier comme racine. Vérifiez `git status` avant chaque commit et excluez `.env`, `media/`, `staticfiles/`, bases locales, environnements virtuels, caches et sauvegardes. Le dépôt distant est `https://github.com/EL2S/nivox.git`.
