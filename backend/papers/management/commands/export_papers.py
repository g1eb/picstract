import json

from django.core.management.base import BaseCommand

from papers.models import Paper

# Set by the database or by import_papers itself, so never copied.
SKIP = {"id", "created_at", "updated_at", "view_count"}  # views belong to the server they happened on


def paper_fields(paper: Paper) -> dict:
    return {f.name: getattr(paper, f.name) for f in Paper._meta.concrete_fields if f.name not in SKIP}


class Command(BaseCommand):
    help = (
        "Write finished Picstracts, drawings included, as one JSON file for import_papers on another "
        "server. Copies papers without running them through the pipeline again."
    )

    def add_arguments(self, parser):
        parser.add_argument("slugs", nargs="*", help="only these papers (default: every published one)")
        parser.add_argument("-o", "--output", help="file to write (default: standard output)")

    def handle(self, *args, slugs, output, **options):
        papers = Paper.objects.filter(is_published=True).prefetch_related("panels", "hashes").order_by("created_at")
        if slugs:
            papers = papers.filter(slug__in=slugs)
        exported = []
        for paper in papers:
            panels = []
            for panel in paper.panels.all():
                with panel.image.open("rb") as f:
                    svg = f.read().decode()
                panels.append({
                    "kind": panel.kind, "order": panel.order, "headline": panel.headline,
                    "caption": panel.caption, "alt_text": panel.alt_text, "svg": svg,
                })
            exported.append({
                "paper": paper_fields(paper),
                "created_at": paper.created_at.isoformat(),
                "hashes": [h.sha256 for h in paper.hashes.all()],
                "panels": panels,
            })
        text = json.dumps({"version": 1, "papers": exported}, ensure_ascii=False, indent=1)
        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(text)
        else:
            self.stdout.write(text, ending="")
        self.stderr.write(f"Exported {len(exported)} paper(s).")
