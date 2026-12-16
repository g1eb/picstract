import hashlib
import shutil
import tempfile
import uuid
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from papers import turnstile
from papers.models import DocumentHash, Job, Paper

from .factories import make_pdf_bytes, upload

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA, UPLOADS_PER_CLIENT_PER_DAY=3, MONTHLY_BUDGET_USD=500)
@mock.patch("papers.views.process_job.delay")
class JobCreateTests(TestCase):
    url = reverse("job-create")

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        patcher = mock.patch("papers.views.turnstile.verify")
        self.verify = patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, data: bytes):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.url, {"file": upload(data), "turnstile_token": "tok"})

    def test_human_check_comes_first(self, delay):
        self.verify.side_effect = turnstile.VerificationFailed("invalid-input-response")
        response = self.post(make_pdf_bytes())
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error_code"], "verification_failed")
        self.assertFalse(Job.objects.exists())
        self.assertEqual(self.verify.call_args.args, ("tok", "127.0.0.1"))

    def test_unreachable_human_check_refuses_upload(self, delay):
        self.verify.side_effect = turnstile.VerificationUnavailable("down")
        response = self.post(make_pdf_bytes())
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error_code"], "verification_unavailable")
        self.assertFalse(Job.objects.exists())

    def test_upload_works_while_signed_in_to_the_admin(self, delay):
        # A browser that is signed in to the admin sends its session cookie with the upload.
        admin = User.objects.create_superuser("admin", "a@example.com", "pw")
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(admin)
        response = self.post(make_pdf_bytes())
        self.assertEqual(response.status_code, 202, response.content)

    def test_new_upload_is_queued(self, delay):
        data = make_pdf_bytes()
        response = self.post(data)

        self.assertEqual(response.status_code, 202)
        job = Job.objects.get(id=response.json()["id"])
        self.assertEqual(job.status, Job.Status.QUEUED)
        self.assertEqual(job.sha256, hashlib.sha256(data).hexdigest())
        self.assertTrue(job.upload.name.endswith(f"{job.id}.pdf"))
        self.assertNotIn("127.0.0.1", job.client_hash)
        delay.assert_called_once_with(str(job.id))

    def test_missing_file(self, delay):
        response = self.client.post(self.url, {})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error_code"], "no_file")

    def test_invalid_pdf_is_rejected_before_queueing(self, delay):
        response = self.post(b"not a pdf at all" * 100)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error_code"], "not_pdf")
        self.assertFalse(Job.objects.exists())
        delay.assert_not_called()

    def test_known_file_returns_existing_paper(self, delay):
        data = make_pdf_bytes()
        paper = Paper.objects.create(title="Sleep and memory", is_published=True)
        DocumentHash.objects.create(sha256=hashlib.sha256(data).hexdigest(), paper=paper)

        response = self.post(data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["paper_slug"], paper.slug)
        self.assertFalse(Job.objects.exists())

    def test_known_file_of_unfinished_paper_returns_running_job(self, delay):
        data = make_pdf_bytes()
        first = self.post(data).json()
        paper = Paper.objects.create(title="Sleep and memory")  # parsed, not yet published
        DocumentHash.objects.create(sha256=hashlib.sha256(data).hexdigest(), paper=paper)
        Job.objects.filter(id=first["id"]).update(paper=paper, status=Job.Status.CLASSIFYING)

        response = self.post(data).json()

        self.assertEqual(response["id"], first["id"])
        self.assertEqual(response["status"], "classifying")

    def test_same_file_in_progress_returns_that_job(self, delay):
        data = make_pdf_bytes()
        first = self.post(data).json()
        second = self.post(data)

        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["id"], first["id"])
        self.assertEqual(Job.objects.count(), 1)

    def test_failed_job_can_be_retried(self, delay):
        data = make_pdf_bytes()
        first = self.post(data).json()
        Job.objects.filter(id=first["id"]).update(status=Job.Status.FAILED)

        second = self.post(data)

        self.assertEqual(second.status_code, 202)
        self.assertNotEqual(second.json()["id"], first["id"])

    def test_daily_limit_per_client(self, delay):
        for pages in range(1, 4):
            self.assertEqual(self.post(make_pdf_bytes(pages=pages)).status_code, 202)

        response = self.post(make_pdf_bytes(pages=4))

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error_code"], "rate_limited")

    def test_staff_signed_in_to_the_admin_skip_the_daily_limit(self, delay):
        self.client.force_login(User.objects.create_user("editor", password="pw", is_staff=True))
        for pages in range(1, 6):
            self.assertEqual(self.post(make_pdf_bytes(pages=pages)).status_code, 202)

    def test_signed_in_non_staff_still_have_the_daily_limit(self, delay):
        self.client.force_login(User.objects.create_user("someone", password="pw"))
        for pages in range(1, 4):
            self.post(make_pdf_bytes(pages=pages))
        self.assertEqual(self.post(make_pdf_bytes(pages=4)).status_code, 429)

    @override_settings(MONTHLY_BUDGET_USD=1)
    def test_staff_still_have_the_monthly_budget(self, delay):
        self.client.force_login(User.objects.create_user("editor", password="pw", is_staff=True))
        Job.objects.create(
            sha256="0" * 64, size_bytes=1, page_count=1, client_hash="other",
            status=Job.Status.DONE, cost_usd=Decimal("0.90"),
        )
        self.assertEqual(self.post(make_pdf_bytes()).status_code, 503)

    def test_duplicates_do_not_count_towards_limit(self, delay):
        data = make_pdf_bytes()
        for _ in range(5):
            self.post(data)
        self.assertEqual(self.post(make_pdf_bytes(pages=3)).status_code, 202)

    @override_settings(MONTHLY_BUDGET_USD=1)
    def test_budget_cap_stops_new_jobs(self, delay):
        Job.objects.create(
            sha256="0" * 64, size_bytes=1, page_count=1, client_hash="other",
            status=Job.Status.DONE, cost_usd=Decimal("0.90"),
        )
        response = self.post(make_pdf_bytes())

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error_code"], "budget_exhausted")


class JobDetailTests(TestCase):
    def test_returns_status_and_paper_slug(self):
        paper = Paper.objects.create(title="Sleep and memory")
        job = Job.objects.create(
            sha256="a" * 64, size_bytes=1, page_count=1, client_hash="x",
            status=Job.Status.DONE, paper=paper,
        )
        response = self.client.get(reverse("job-detail", args=[job.id]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "done")
        self.assertEqual(response.json()["paper_slug"], paper.slug)

    def test_unknown_job(self):
        response = self.client.get(reverse("job-detail", args=[uuid.uuid4()]))
        self.assertEqual(response.status_code, 404)
