from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from papers.models import Job
from papers.pipeline import finish


def make_job(**fields) -> Job:
    return Job.objects.create(sha256="a" * 64, size_bytes=1, page_count=1, client_hash="h" * 64,
                              original_filename="my thesis draft.pdf", **fields)


class PrivacyTests(TestCase):
    def test_finished_job_forgets_the_file_name(self):
        job = make_job()
        finish(job, Job.Status.REJECTED, "x", "y")
        job.refresh_from_db()
        self.assertEqual(job.original_filename, "")

    def test_old_upload_fingerprints_are_erased(self):
        old, recent = make_job(), make_job()
        Job.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=1, minutes=1))
        out = StringIO()
        call_command("forget_uploaders", stdout=out)
        old.refresh_from_db()
        recent.refresh_from_db()
        self.assertEqual(old.client_hash, "")
        self.assertEqual(recent.client_hash, "h" * 64)
        self.assertIn("Erased 1", out.getvalue())
