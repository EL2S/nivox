from django.core.management.base import BaseCommand

from apps.newsletter.editorial_delivery import process_editorial_notifications


class Command(BaseCommand):
    help = "Envoie les notifications newsletter des nouvelles publications NIVOX."

    def add_arguments(self, parser):
        parser.add_argument("--batch-size", type=int, default=50, help="Nombre maximal d’e-mails par campagne et par exécution.")
        parser.add_argument("--max-campaigns", type=int, default=20)
        parser.add_argument("--database", default="default")

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        max_campaigns = options["max_campaigns"]
        if batch_size < 1 or max_campaigns < 1:
            self.stderr.write("--batch-size et --max-campaigns doivent être supérieurs à zéro.")
            return
        result = process_editorial_notifications(batch_size, max_campaigns, options["database"])
        if result["deferred"]:
            self.stdout.write(self.style.WARNING("Envoi différé : configuration SMTP absente ou invalide."))
            return
        self.stdout.write(self.style.SUCCESS(
            "Traitement terminé — campagnes : {campaigns}, envoyés : {sent}, échecs : {failed}, ignorés : {skipped}.".format(**result)
        ))
