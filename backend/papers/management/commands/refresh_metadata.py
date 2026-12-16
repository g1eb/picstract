import re

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from papers.bibtex import make_bibtex
from papers.identifiers import arxiv_year, title_key
from papers.metadata import look_up
from papers.models import Paper


class Command(BaseCommand):
    help = (
        "Look up papers' title, authors, year and journal on arXiv and Crossref, and show what differs. "
        "With --apply, correct them: a paper whose title changes gets a new address, and its old one keeps working."
    )

    def add_arguments(self, parser):
        parser.add_argument("slugs", nargs="*", help="papers to check")
        parser.add_argument("--all", action="store_true", help="check every paper with a DOI or arXiv ID")
        parser.add_argument("--apply", action="store_true", help="save the corrections (default: only show them)")

    def handle(self, *args, slugs, all, apply, **options):
        if bool(slugs) == all:
            raise CommandError("Give paper slugs or --all, not both.")
        papers = Paper.objects.filter(removed_at__isnull=True)
        if slugs:
            papers = papers.filter(slug__in=slugs)
            missing = set(slugs) - set(papers.values_list("slug", flat=True))
            if missing:
                raise CommandError(f"No paper with slug: {', '.join(sorted(missing))}")
        papers = papers.exclude(doi__isnull=True, arxiv_id__isnull=True)

        changed, total = 0, papers.count()  # counted first: a corrected paper may no longer match its slug
        for paper in papers.order_by("pk"):
            changes = self.changes(paper)
            if not changes:
                continue
            changed += 1
            self.stdout.write(f"\n{paper.slug}")
            for name, (old, new) in changes.items():
                if name == "authors":
                    self.stdout.write(f"  authors: {self.names(old)}\n        -> {self.names(new)}")
                else:
                    self.stdout.write(f"  {name}: {old!r}\n        -> {new!r}")
            if apply:
                self.save(paper, changes)
                self.stdout.write(self.style.SUCCESS(f"  saved as {paper.slug}"))

        verb = "Corrected" if apply else "Would correct"
        self.stdout.write(f"\n{verb} {changed} of {total} papers.")
        if changed and not apply:
            self.stdout.write("Check the changes above, then run again with --apply.")

    def changes(self, paper: Paper) -> dict:
        found = look_up(paper.doi, paper.arxiv_id)
        if not found:
            self.stderr.write(f"{paper.slug}: no record found, or the lookup failed")
            return {}
        # As for uploads: papers are dated by first appearance, which for a preprint is its arXiv ID.
        years = [y for y in (found.year, arxiv_year(paper.arxiv_id)) if y]
        new = {
            "title": found.title,
            "authors": found.authors,
            "year": min(years) if years else None,
            "venue": found.venue,
            "doi": None if paper.doi else found.doi,
        }
        # Only what the lookup knows, and only what differs.
        changes = {name: (getattr(paper, name), value) for name, value in new.items()
                   if value and value != getattr(paper, name)}
        doi = changes.get("doi", (None, None))[1]
        if doi and Paper.objects.filter(doi=doi).exclude(pk=paper.pk).exists():
            self.stderr.write(f"{paper.slug}: another paper already has DOI {doi}; leaving the DOI out")
            del changes["doi"]
        return changes

    @transaction.atomic
    def save(self, paper: Paper, changes: dict) -> None:
        for name, (_, value) in changes.items():
            setattr(paper, name, value)
        first_last = paper.authors[0]["last"] if paper.authors else ""
        paper.title_key = title_key(paper.title, first_last)
        paper.bibtex = make_bibtex(
            title=paper.title, authors=paper.authors, year=paper.year, venue=paper.venue,
            doi=paper.doi, arxiv_id=paper.arxiv_id,
        )
        paper.save()
        # A new address only for a different title, not for a dash or capital letter written otherwise.
        if "title" in changes and self.words(changes["title"][0]) != self.words(changes["title"][1]):
            paper.renew_slug()

    @staticmethod
    def words(title: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", title.lower())

    @staticmethod
    def names(authors: list[dict]) -> str:
        shown = ", ".join(f"{a['first']} {a['last']}".strip() for a in authors[:3])
        return f"{shown} and {len(authors) - 3} more" if len(authors) > 3 else shown
