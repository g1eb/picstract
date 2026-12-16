from datetime import datetime, timezone
from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from papers.budget import next_month_start
from papers.models import Job

from .factories import make_pdf_bytes, upload


@override_settings(UPLOADS_PAUSED=False, MONTHLY_BUDGET_USD=500)
class UploadStatusTests(TestCase):
    url = reverse("upload-status")

    def test_open(self):
        self.assertEqual(self.client.get(self.url).json(), {"open": True, "reason": None, "reopens_at": None})

    @override_settings(UPLOADS_PAUSED=True)
    def test_paused_by_hand(self):
        self.assertEqual(self.client.get(self.url).json(), {"open": False, "reason": "paused", "reopens_at": None})

    @override_settings(MONTHLY_BUDGET_USD=10)
    def test_budget_used_up_reopens_next_month(self):
        Job.objects.create(sha256="a" * 64, size_bytes=1, page_count=1, status=Job.Status.DONE,
                           cost_usd=Decimal("9.80"))
        data = self.client.get(self.url).json()
        self.assertEqual((data["open"], data["reason"]), (False, "budget"))
        self.assertEqual(data["reopens_at"], next_month_start().isoformat())

    @override_settings(UPLOADS_PAUSED=True)
    @mock.patch("papers.views.process_job.delay")
    @mock.patch("papers.views.turnstile.verify")
    def test_paused_uploads_are_refused(self, verify, delay):
        response = self.client.post(reverse("job-create"), {"file": upload(make_pdf_bytes()), "turnstile_token": "t"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error_code"], "uploads_paused")
        self.assertFalse(Job.objects.exists())
        verify.assert_not_called()

    def test_next_month_start(self):
        for now, expected in [
            (datetime(2026, 12, 15, 20, 0, tzinfo=timezone.utc), datetime(2027, 1, 1, tzinfo=timezone.utc)),
            (datetime(2027, 1, 31, 23, 59, tzinfo=timezone.utc), datetime(2027, 2, 1, tzinfo=timezone.utc)),
        ]:
            with mock.patch("papers.budget.timezone.now", return_value=now):
                self.assertEqual(next_month_start(), expected)
