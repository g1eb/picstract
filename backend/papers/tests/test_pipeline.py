import shutil
import tempfile
from unittest import mock

from django.core.files.base import ContentFile
from django.test import TestCase, override_settings

from papers.grobid import GrobidRejected, GrobidUnavailable
from papers.models import DocumentHash, Job, Paper
from papers.tasks import process_job

from .factories import make_pdf_bytes
from .tei_factory import make_tei

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class ParsingStageTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def make_job(self, sha="a" * 64, pdf: bytes | None = None) -> Job:
        job = Job(sha256=sha, size_bytes=1, page_count=2, client_hash="c")
        job.upload.save(f"{job.id}.pdf", ContentFile(pdf or make_pdf_bytes()), save=False)
        job.save()
        return job

    def run_job(self, job: Job, tei: str | None = None, **grobid_mock) -> Job:
        if tei is not None:
            grobid_mock = {"return_value": tei}
        with (
            mock.patch("papers.pipeline.grobid.process_fulltext", **grobid_mock),
            mock.patch("papers.tasks.pipeline.run_classification"),  # covered in test_classify
        ):
            process_job.apply(args=[str(job.id)])
        job.refresh_from_db()
        return job

    def test_new_paper_is_created_and_pdf_deleted(self):
        job = self.make_job()
        path = job.upload.path

        job = self.run_job(job, make_tei())

        self.assertEqual(job.status, Job.Status.CLASSIFYING)
        self.assertFalse(job.upload)
        self.assertFalse(shutil.os.path.exists(path))
        paper = job.paper
        self.assertEqual(paper.doi, "10.1000/sleep.2024.1")
        self.assertEqual(paper.visibility, Paper.Visibility.PUBLIC)
        self.assertFalse(paper.is_published)
        self.assertIn("@article{lovelace2024sleep,", paper.bibtex)
        self.assertEqual(job.extracted["sections"][1]["heading"], "Methods")
        self.assertTrue(DocumentHash.objects.filter(sha256=job.sha256, paper=paper).exists())

    def test_paper_without_identifiers_is_unlisted(self):
        job = self.run_job(self.make_job(), make_tei(doi=None))
        self.assertEqual(job.paper.visibility, Paper.Visibility.UNLISTED)

    def test_arxiv_stamp_on_first_page_is_used(self):
        pdf = make_pdf_bytes(text="arXiv:2403.01234v1 [q-bio.NC] " + "memory " * 60)
        job = self.run_job(self.make_job(pdf=pdf), make_tei(doi=None))
        self.assertEqual(job.paper.arxiv_id, "2403.01234")
        self.assertEqual(job.paper.visibility, Paper.Visibility.PUBLIC)

    def test_revised_arxiv_version_is_dated_by_first_submission(self):
        job = self.run_job(self.make_job(), make_tei(doi=None, arxiv="arXiv:1706.03762v7", year="2023-08-02"))
        self.assertEqual(job.paper.year, 2017)
        self.assertIn("{lovelace2017sleep,", job.paper.bibtex)

    def test_published_duplicate_by_doi_finishes_for_free(self):
        existing = Paper.objects.create(title="Sleep paper", doi="10.1000/sleep.2024.1", is_published=True)

        job = self.run_job(self.make_job(sha="b" * 64), make_tei())

        self.assertEqual(job.status, Job.Status.DONE)
        self.assertEqual(job.paper, existing)
        self.assertEqual(Paper.objects.count(), 1)
        self.assertTrue(DocumentHash.objects.filter(sha256="b" * 64, paper=existing).exists())
        self.assertFalse(job.upload)

    def test_duplicate_by_title_and_author_without_identifiers(self):
        first = self.run_job(self.make_job(sha="c" * 64), make_tei(doi=None))
        Paper.objects.filter(pk=first.paper_id).update(is_published=True)

        second = self.run_job(self.make_job(sha="d" * 64), make_tei(doi=None, title="SLEEP strengthens spatial memory in adult mice"))

        self.assertEqual(second.status, Job.Status.DONE)
        self.assertEqual(second.paper_id, first.paper_id)

    def test_conflicting_doi_is_not_a_duplicate(self):
        other = Paper.objects.create(title="x", doi="10.1000/other", is_published=True)
        Paper.objects.filter(pk=other.pk).update(
            title_key="sleepstrengthensspatialmemoryinadultmice:lovelace"
        )
        job = self.run_job(self.make_job(), make_tei())
        self.assertEqual(job.status, Job.Status.CLASSIFYING)
        self.assertNotEqual(job.paper_id, other.pk)

    def test_publisher_copy_upgrades_unlisted_preprint(self):
        first = self.run_job(self.make_job(sha="e" * 64), make_tei(doi=None))
        Job.objects.filter(pk=first.pk).update(status=Job.Status.FAILED)

        second = self.run_job(self.make_job(sha="f" * 64), make_tei())

        self.assertEqual(second.paper_id, first.paper_id)
        self.assertEqual(second.paper.doi, "10.1000/sleep.2024.1")
        self.assertEqual(second.paper.visibility, Paper.Visibility.PUBLIC)

    def test_same_paper_already_in_progress(self):
        self.run_job(self.make_job(sha="1" * 64), make_tei())  # stays in CLASSIFYING
        job = self.run_job(self.make_job(sha="2" * 64), make_tei())
        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(job.error_code, "in_progress_elsewhere")

    def test_not_a_research_article(self):
        cases = {
            "words": make_tei(words_per_section=100),
            "references": make_tei(references=0),
            "title": make_tei(title=""),
        }
        for name, tei in cases.items():
            with self.subTest(name):
                job = self.run_job(self.make_job(sha=name.ljust(64, "0")), tei)
                self.assertEqual(job.status, Job.Status.REJECTED)
                self.assertEqual(job.error_code, "not_research_article")
                self.assertFalse(job.upload)
                self.assertEqual(job.extracted, {})
        self.assertFalse(Paper.objects.exists())

    def test_article_without_section_headings_is_accepted(self):
        # Short Science / Nature reports run as one block of text.
        job = self.run_job(self.make_job(), make_tei(sections=("",), words_per_section=3000))
        self.assertEqual(job.status, Job.Status.CLASSIFYING)

    def test_unparseable_pdf(self):
        job = self.run_job(self.make_job(), side_effect=GrobidRejected("204"))
        self.assertEqual(job.status, Job.Status.REJECTED)
        self.assertEqual(job.error_code, "unparseable")

    def test_grobid_down_fails_after_retries(self):
        with mock.patch("papers.tasks.process_job.retry", side_effect=AssertionError("retried")) as retry:
            job = self.make_job()
            with mock.patch("papers.pipeline.grobid.process_fulltext", side_effect=GrobidUnavailable("down")):
                with self.assertRaises(AssertionError):
                    process_job.apply(args=[str(job.id)], throw=True)
            retry.assert_called_once()

        job = self.make_job(sha="9" * 64)
        with mock.patch("papers.pipeline.grobid.process_fulltext", side_effect=GrobidUnavailable("down")):
            process_job.apply(args=[str(job.id)], retries=3)
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(job.error_code, "parser_unavailable")
        self.assertFalse(job.upload)

    def test_unexpected_error_fails_job(self):
        job = self.run_job(self.make_job(), side_effect=RuntimeError("boom"))
        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(job.error_code, "internal_error")

    def test_finished_job_is_not_reprocessed(self):
        job = self.make_job()
        Job.objects.filter(pk=job.pk).update(status=Job.Status.DONE)
        with mock.patch("papers.pipeline.run_parsing") as run:
            process_job.apply(args=[str(job.id)])
        run.assert_not_called()
