from django.core.management.base import BaseCommand, CommandError

from papers import pipeline
from papers.budget import budget_available
from papers.models import Job, Paper


class Command(BaseCommand):
    help = "Draw the panels of published papers again, e.g. after the drawing style changes."

    def add_arguments(self, parser):
        parser.add_argument("slugs", nargs="*", help="papers to redraw")
        parser.add_argument("--all", action="store_true", help="redraw every published paper")

    def handle(self, *args, slugs, all, **options):
        if bool(slugs) == all:
            raise CommandError("Give paper slugs or --all, not both.")
        papers = Paper.objects.filter(is_published=True)
        if slugs:
            papers = papers.filter(slug__in=slugs)
            missing = set(slugs) - set(papers.values_list("slug", flat=True))
            if missing:
                raise CommandError(f"No published paper with slug: {', '.join(sorted(missing))}")

        for paper in papers.order_by("pk"):
            if not budget_available():
                raise CommandError("The monthly budget is used up; stopping.")
            # A job of its own, so the spend counts towards the monthly budget like any other.
            job = Job.objects.create(sha256="0" * 64, size_bytes=0, page_count=0, client_hash="redraw",
                                     original_filename="(redraw)", paper=paper,
                                     status=Job.Status.ILLUSTRATING)
            try:
                pipeline.run_illustration(job, redraw=True)
            except pipeline.StageError as exc:
                pipeline.finish(job, exc.status, exc.code, exc.message)
            except Exception as exc:
                pipeline.finish(job, Job.Status.FAILED, "internal_error", str(exc)[:200])
                self.stderr.write(f"{paper.slug}: failed ({exc})")
                continue
            job.refresh_from_db()
            self.stdout.write(f"{paper.slug}: {job.status}, ${job.cost_usd}")
