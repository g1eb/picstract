from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase

from papers.metadata import Metadata
from papers.models import Paper

BANNER = "EUROPEAN ORGANISATION FOR NUCLEAR RESEARCH (CERN)"
TITLE = "Observation of a new particle in the search for the Standard Model Higgs boson"
FOUND = Metadata(
    title=TITLE, authors=[{"first": "G.", "last": "Aad"}], year=2012, venue="Physics Letters B",
    doi="10.1016/j.physletb.2012.08.020",
)


class RefreshMetadataTests(TestCase):
    def setUp(self):
        self.paper = Paper.objects.create(
            title=BANNER, authors=[{"first": "G", "last": "Aad"}], year=2012, arxiv_id="1207.7214",
            is_published=True, visibility=Paper.Visibility.PUBLIC, bibtex="@misc{aad2012european,...}",
        )
        self.old_slug = self.paper.slug

    def run_command(self, *args, found=FOUND):
        out, err = StringIO(), StringIO()
        with mock.patch("papers.management.commands.refresh_metadata.look_up", return_value=found) as look_up:
            call_command("refresh_metadata", *args, stdout=out, stderr=err)
        self.paper.refresh_from_db()
        return out.getvalue(), err.getvalue(), look_up

    def test_shows_the_corrections_without_saving_them(self):
        out, _, look_up = self.run_command(self.old_slug)

        look_up.assert_called_once_with(None, "1207.7214")
        self.assertIn(f"title: {BANNER!r}\n        -> {TITLE!r}", out)
        self.assertIn("venue: ''\n        -> 'Physics Letters B'", out)
        self.assertIn("Would correct 1 of 1 papers.", out)
        self.assertEqual((self.paper.title, self.paper.slug), (BANNER, self.old_slug))

    def test_apply_corrects_the_paper_and_its_address(self):
        out, _, _ = self.run_command(self.old_slug, "--apply")

        self.assertEqual(self.paper.title, TITLE)
        self.assertEqual(self.paper.venue, "Physics Letters B")
        self.assertEqual(self.paper.doi, "10.1016/j.physletb.2012.08.020")
        self.assertEqual(self.paper.authors, [{"first": "G.", "last": "Aad"}])
        self.assertTrue(self.paper.slug.startswith("observation-of-a-new-particle-"))
        self.assertIn("observationofanewparticle", self.paper.title_key)
        self.assertIn("@article{aad2012observation,", self.paper.bibtex)
        self.assertIn(f"saved as {self.paper.slug}", out)
        self.assertIn("Corrected 1 of 1 papers.", out)
        self.assertEqual(Paper.objects.get(old_slugs__slug=self.old_slug), self.paper)

    def test_title_written_slightly_differently_keeps_its_address(self):
        Paper.objects.filter(pk=self.paper.pk).update(title="A Dual-RNA-Guided DNA Endonuclease")
        self.run_command(self.old_slug, "--apply", found=Metadata(title="A Dual-RNA–Guided DNA Endonuclease"))
        self.assertEqual(self.paper.title, "A Dual-RNA–Guided DNA Endonuclease")
        self.assertEqual(self.paper.slug, self.old_slug)

    def test_nothing_to_correct(self):
        Paper.objects.filter(pk=self.paper.pk).update(
            title=TITLE, venue="Physics Letters B", doi="10.1016/j.physletb.2012.08.020",
            authors=[{"first": "G.", "last": "Aad"}],
        )
        out, _, _ = self.run_command("--all", "--apply")
        self.assertIn("Corrected 0 of 1 papers.", out)
        self.assertFalse(self.paper.old_slugs.exists())

    def test_a_doi_another_paper_has_is_left_out(self):
        Paper.objects.create(title="Publisher copy", doi="10.1016/j.physletb.2012.08.020")
        _, err, _ = self.run_command(self.old_slug, "--apply")
        self.assertIn("another paper already has DOI", err)
        self.assertIsNone(self.paper.doi)
        self.assertEqual(self.paper.title, TITLE)

    def test_no_record_changes_nothing(self):
        _, err, _ = self.run_command("--all", "--apply", found=None)
        self.assertIn("no record found", err)
        self.assertEqual(self.paper.title, BANNER)

    def test_papers_without_identifiers_and_removed_papers_are_skipped(self):
        Paper.objects.create(title="No identifiers")
        Paper.objects.filter(pk=self.paper.pk).update(removed_at="2026-01-01T00:00Z")
        _, _, look_up = self.run_command("--all", "--apply")
        look_up.assert_not_called()

    def test_slugs_or_all(self):
        with self.assertRaises(CommandError):
            call_command("refresh_metadata")
        with self.assertRaises(CommandError):
            call_command("refresh_metadata", "no-such-paper")
