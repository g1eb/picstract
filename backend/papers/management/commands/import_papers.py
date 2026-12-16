import json
import sys

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils.dateparse import parse_datetime

from papers.categories import guess_category
from papers.models import DocumentHash, Panel, Paper


class Command(BaseCommand):
    help = (
        "Add the Picstracts in a file from export_papers. Papers this server already has (same "
        "link, DOI, arXiv ID or PDF) are skipped, so running it twice changes nothing."
    )

    def add_arguments(self, parser):
        parser.add_argument("file", help="the exported JSON file, or - for standard input")
        parser.add_argument("--dry-run", action="store_true", help="only say what would be added")

    def handle(self, *args, file, dry_run, **options):
        try:
            data = json.load(sys.stdin if file == "-" else open(file, encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise CommandError(f"Could not read {file}: {e}")
        if data.get("version") != 1:
            raise CommandError("Not a file from export_papers.")

        added = skipped = 0
        for item in data["papers"]:
            fields = item["paper"]
            if reason := self.already_here(fields, item["hashes"]):
                self.stdout.write(f"Skipped (already here, {reason}): {fields['title'][:70]}")
                skipped += 1
                continue
            if not dry_run:
                self.add(item)
            self.stdout.write(f"{'Would add' if dry_run else 'Added'}: /p/{fields['slug']}")
            added += 1
        self.stdout.write(f"{'Would add' if dry_run else 'Added'} {added}, skipped {skipped}.")

    def already_here(self, fields: dict, hashes: list[str]) -> str:
        if Paper.objects.filter(slug=fields["slug"]).exists():
            return "same link"
        ids = Q()
        if fields.get("doi"):
            ids |= Q(doi=fields["doi"])
        if fields.get("arxiv_id"):
            ids |= Q(arxiv_id=fields["arxiv_id"])
        if ids and Paper.objects.filter(ids).exists():
            return "same DOI or arXiv ID"
        if DocumentHash.objects.filter(sha256__in=hashes).exists():
            return "same PDF"
        return ""

    @transaction.atomic
    def add(self, item: dict) -> None:
        fields = item["paper"]
        # Files exported before categories existed: guess one, as the migration did here.
        fields.setdefault("category", guess_category(fields.get("field", "")))
        paper = Paper.objects.create(**fields)
        # created_at is set on create; keep the original so the gallery order stays the same.
        Paper.objects.filter(pk=paper.pk).update(created_at=parse_datetime(item["created_at"]))
        DocumentHash.objects.bulk_create(DocumentHash(sha256=h, paper=paper) for h in item["hashes"])
        for p in item["panels"]:
            panel = Panel(paper=paper, kind=p["kind"], order=p["order"], headline=p["headline"],
                          caption=p["caption"], alt_text=p["alt_text"])
            panel.image.save(f"{paper.pk}-{p['kind']}.svg", ContentFile(p["svg"].encode()), save=False)
            panel.save()
