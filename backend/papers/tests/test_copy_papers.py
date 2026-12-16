import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from io import StringIO

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import TestCase, override_settings

from papers.models import DocumentHash, Panel, Paper

MEDIA = tempfile.mkdtemp()
OLD = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)


def make_paper(title: str, doi: str | None, sha: str, published: bool = True) -> Paper:
    paper = Paper.objects.create(title=title, doi=doi, field="Biology", is_published=published,
                                 analysis={"why": {"summary": "s"}}, authors=[{"first": "A", "last": "B"}])
    Paper.objects.filter(pk=paper.pk).update(created_at=OLD)
    DocumentHash.objects.create(sha256=sha * 64, paper=paper)
    for order, kind in enumerate(["why", "how", "what"]):
        panel = Panel(paper=paper, kind=kind, order=order, headline=f"{kind} headline", caption="c", alt_text="a")
        panel.image.save(f"{paper.pk}-{kind}.svg", ContentFile(f"<svg>{title} {kind}</svg>".encode()), save=False)
        panel.save()
    return paper


def export(*slugs) -> str:
    out = StringIO()
    call_command("export_papers", *slugs, stdout=out, stderr=StringIO())
    return out.getvalue()


def import_(text: str, *args) -> str:
    path = os.path.join(MEDIA, "export.json")
    with open(path, "w") as f:
        f.write(text)
    out = StringIO()
    call_command("import_papers", path, *args, stdout=out)
    return out.getvalue()


@override_settings(MEDIA_ROOT=MEDIA)
class CopyPapersTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def test_round_trip_onto_an_empty_server(self):
        paper = make_paper("Cats", "10.1/cats", "a")
        make_paper("Draft", None, "b", published=False)  # unfinished: not exported
        text = export()
        self.assertEqual(len(json.loads(text)["papers"]), 1)
        slug = paper.slug
        Paper.objects.all().delete()

        out = import_(text)
        self.assertIn("Added 1, skipped 0", out)
        copy = Paper.objects.get(slug=slug)
        self.assertEqual((copy.title, copy.doi, copy.field, copy.created_at), ("Cats", "10.1/cats", "Biology", OLD))
        self.assertEqual(copy.analysis, {"why": {"summary": "s"}})
        self.assertTrue(copy.is_published)
        self.assertEqual(list(copy.hashes.values_list("sha256", flat=True)), ["a" * 64])
        self.assertEqual([p.kind for p in copy.panels.all()], ["why", "how", "what"])
        with copy.panels.get(kind="how").image.open("rb") as f:
            self.assertEqual(f.read(), b"<svg>Cats how</svg>")

    def test_old_exports_get_a_category_and_views_stay_behind(self):
        paper = make_paper("Cats", "10.1/cats", "a")
        Paper.objects.filter(pk=paper.pk).update(view_count=40)
        data = json.loads(export())
        self.assertNotIn("view_count", data["papers"][0]["paper"])
        del data["papers"][0]["paper"]["category"]  # as in files exported before categories existed
        Paper.objects.all().delete()

        import_(json.dumps(data))

        copy = Paper.objects.get(slug=paper.slug)
        self.assertEqual((copy.category, copy.view_count), ("biology", 0))

    def test_ids_are_new_so_existing_papers_are_untouched(self):
        mine = make_paper("Cats", "10.1/cats", "a")
        text = export()
        Paper.objects.all().delete()
        theirs = make_paper("Dogs", "10.1/dogs", "c")  # the server's own paper, maybe with the same id
        import_(text)
        theirs.refresh_from_db()
        self.assertEqual(theirs.title, "Dogs")
        self.assertEqual(Paper.objects.count(), 2)
        self.assertTrue(Paper.objects.filter(slug=mine.slug).exists())

    def test_papers_already_here_are_skipped(self):
        make_paper("Cats", "10.1/cats", "a")
        text = export()
        self.assertIn("Added 0, skipped 1", import_(text))  # same link

        Paper.objects.all().delete()
        make_paper("Cats, uploaded on the server", "10.1/cats", "z")
        self.assertIn("same DOI", import_(text))

        Paper.objects.all().delete()
        make_paper("Cats, no DOI", None, "a")
        self.assertIn("same PDF", import_(text))
        self.assertEqual(Paper.objects.count(), 1)

    def test_dry_run_changes_nothing(self):
        make_paper("Cats", "10.1/cats", "a")
        text = export()
        Paper.objects.all().delete()
        self.assertIn("Would add 1", import_(text, "--dry-run"))
        self.assertEqual(Paper.objects.count(), 0)
