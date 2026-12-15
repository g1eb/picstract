from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from papers.models import Job

# The daily upload limit only looks back this far, so older fingerprints serve no purpose.
KEEP = timedelta(days=1)


class Command(BaseCommand):
    help = "Erase the hashed IP fingerprints of uploads older than the daily upload limit's window. Run daily."

    def handle(self, *args, **options):
        erased = (
            Job.objects.filter(created_at__lt=timezone.now() - KEEP)
            .exclude(client_hash="")
            .update(client_hash="")
        )
        self.stdout.write(f"Erased {erased} upload fingerprint(s).")
