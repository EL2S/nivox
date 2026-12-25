from django.core.management.base import BaseCommand

from apps.core.media_cleanup import retry_pending_media_deletions


class Command(BaseCommand):
    help = "Reprend les suppressions de médias que le stockage avait refusées."

    def add_arguments(self, parser):
        parser.add_argument("--database", default="default")
        parser.add_argument("--limit", type=int)

    def handle(self, *args, **options):
        results = retry_pending_media_deletions(
            using=options["database"], limit=options["limit"]
        )
        self.stdout.write(
            self.style.SUCCESS(
                "Nettoyage des médias terminé : "
                f"{results['deleted']} supprimé(s), "
                f"{results['retained']} conservé(s) car encore référencé(s), "
                f"{results['failed']} échec(s) à reprendre."
            )
        )
