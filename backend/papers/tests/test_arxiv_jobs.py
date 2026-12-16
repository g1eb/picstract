import shutil
import tempfile
from unittest import mock

import requests
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from papers import turnstile
from papers.arxiv import ArxivPdfError
from papers.metadata import Metadata
from papers.models import Job, Paper

from .factories import make_pdf_bytes

MEDIA = tempfile.mkdtemp()
FOUND = Metadata(title="Attention Is All You Need", year=2017)


@override_settings(MEDIA_ROOT=MEDIA, UPLOADS_PER_CLIENT_PER_DAY=3, MONTHLY_BUDGET_USD=500, UPLOADS_PAUSED=False)
@mock.patch("papers.views.process_job.delay")
class ArxivJobTests(TestCase):
    url = reverse("job-create-arxiv")

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        for target, kwargs in [
            ("papers.views.turnstile.verify", {}),
            ("papers.views.metadata.from_arxiv", {"return_value": FOUND}),
            ("papers.views.fetch_pdf", {"return_value": make_pdf_bytes()}),
            ("papers.views.metadata.find_arxiv_id", {"return_value": "1602.03837"}),
        ]:
            patcher = mock.patch(target, **kwargs)
            setattr(self, target.rsplit(".", 1)[1], patcher.start())
            self.addCleanup(patcher.stop)

    def post(self, link="https://arxiv.org/abs/1706.03762v7"):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.url, {"url": link, "turnstile_token": "tok"}, content_type="application/json")

    def test_new_paper_is_fetched_and_queued(self, delay):
        response = self.post()

        self.assertEqual(response.status_code, 202, response.content)
        job = Job.objects.get(id=response.json()["id"])
        self.assertEqual(job.status, Job.Status.QUEUED)
        self.assertEqual(job.original_filename, "arXiv-1706.03762.pdf")
        self.assertTrue(job.upload)
        self.from_arxiv.assert_called_once_with("1706.03762")
        self.fetch_pdf.assert_called_once_with("1706.03762")
        delay.assert_called_once_with(str(job.id))

    def test_paper_already_here_is_answered_without_asking_arxiv(self, delay):
        paper = Paper.objects.create(title="Attention Is All You Need", arxiv_id="1706.03762", is_published=True)

        response = self.post("arXiv:1706.03762")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "id": None, "status": "done", "paper_slug": paper.slug, "paper_title": "Attention Is All You Need",
        })
        self.from_arxiv.assert_not_called()
        self.fetch_pdf.assert_not_called()
        self.assertFalse(Job.objects.exists())

    def test_removed_paper_is_refused(self, delay):
        Paper.objects.create(title="Taken down", arxiv_id="1706.03762", removed_at=timezone.now())
        response = self.post()
        self.assertEqual((response.status_code, response.json()["error_code"]), (403, "removed"))
        self.fetch_pdf.assert_not_called()

    def test_human_check_comes_first(self, delay):
        self.verify.side_effect = turnstile.VerificationFailed("bad")
        response = self.post()
        self.assertEqual(response.status_code, 403)
        self.from_arxiv.assert_not_called()

    def test_not_an_arxiv_link(self, delay):
        for link in ["https://example.com/paper.pdf", "", "http://169.254.169.254/latest/meta-data", "10.1103"]:
            with self.subTest(link):
                response = self.post(link)
                self.assertEqual((response.status_code, response.json()["error_code"]), (400, "not_arxiv"))
        self.from_arxiv.assert_not_called()
        self.fetch_pdf.assert_not_called()

    def test_paper_not_on_arxiv(self, delay):
        self.from_arxiv.return_value = None
        response = self.post("https://arxiv.org/abs/2999.99999")
        self.assertEqual((response.status_code, response.json()["error_code"]), (404, "arxiv_not_found"))
        self.fetch_pdf.assert_not_called()

    def test_arxiv_unreachable(self, delay):
        self.from_arxiv.side_effect = requests.ConnectionError("down")
        with self.assertLogs("papers.views", "WARNING"):
            response = self.post()
        self.assertEqual((response.status_code, response.json()["error_code"]), (503, "arxiv_unavailable"))

    def test_pdf_problems(self, delay):
        for code, http in [("too_large", 413), ("no_pdf", 404), ("arxiv_unavailable", 503)]:
            with self.subTest(code):
                self.fetch_pdf.side_effect = ArxivPdfError(code, "message")
                response = self.post()
                self.assertEqual((response.status_code, response.json()["error_code"]), (http, code))
        self.assertFalse(Job.objects.exists())

    def test_same_pdf_twice_returns_the_first_job(self, delay):
        first = self.post().json()
        second = self.post()
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["id"], first["id"])
        self.assertEqual(Job.objects.count(), 1)

    def test_daily_limit_applies(self, delay):
        for n in range(3):
            self.fetch_pdf.return_value = make_pdf_bytes(text=f"paper {n} " * 80)
            self.assertEqual(self.post().status_code, 202)
        self.fetch_pdf.return_value = make_pdf_bytes(text="one more " * 80)
        response = self.post()
        self.assertEqual((response.status_code, response.json()["error_code"]), (429, "rate_limited"))

    @override_settings(UPLOADS_PAUSED=True)
    def test_paused(self, delay):
        self.assertEqual(self.post().status_code, 503)
        self.from_arxiv.assert_not_called()

    def test_doi_leads_to_the_paper_on_arxiv(self, delay):
        response = self.post("https://doi.org/10.1103/PhysRevLett.116.061102")

        self.assertEqual(response.status_code, 202, response.content)
        self.find_arxiv_id.assert_called_once_with("10.1103/physrevlett.116.061102")
        self.fetch_pdf.assert_called_once_with("1602.03837")
        self.assertEqual(Job.objects.get().original_filename, "arXiv-1602.03837.pdf")

    def test_doi_of_a_paper_already_here(self, delay):
        paper = Paper.objects.create(title="Gravitational waves", doi="10.1103/physrevlett.116.061102", is_published=True)
        response = self.post("10.1103/PhysRevLett.116.061102")
        self.assertEqual((response.status_code, response.json()["paper_slug"]), (200, paper.slug))
        self.find_arxiv_id.assert_not_called()

    def test_doi_found_on_arxiv_for_a_paper_already_here_by_its_arxiv_id(self, delay):
        paper = Paper.objects.create(title="Gravitational waves", arxiv_id="1602.03837", is_published=True)
        response = self.post("doi:10.1103/PhysRevLett.116.061102")
        self.assertEqual((response.status_code, response.json()["paper_slug"]), (200, paper.slug))
        self.fetch_pdf.assert_not_called()

    def test_doi_not_on_arxiv(self, delay):
        self.find_arxiv_id.return_value = None
        response = self.post("10.1038/s41586-021-03819-2")
        self.assertEqual((response.status_code, response.json()["error_code"]), (404, "not_on_arxiv"))
        self.fetch_pdf.assert_not_called()

    def test_doi_lookup_unreachable(self, delay):
        self.find_arxiv_id.side_effect = requests.ConnectionError("down")
        with self.assertLogs("papers.views", "WARNING"):
            response = self.post("10.1038/s41586-021-03819-2")
        self.assertEqual((response.status_code, response.json()["error_code"]), (503, "arxiv_unavailable"))
