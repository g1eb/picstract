import hashlib
import os
import shutil
import tempfile
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.urls import reverse

from papers.models import DocumentHash, Job, Panel, Paper
from papers.tasks import process_job

from .factories import make_pdf_bytes, upload
from .tei_factory import make_tei
from .test_illustration import drawn

MEDIA = tempfile.mkdtemp()


def make_paper(sha="a" * 64) -> Paper:
    paper = Paper.objects.create(title="Sleep Strengthens Spatial Memory in Adult Mice", doi="10.1000/sleep.2024.1",
                                 visibility=Paper.Visibility.PUBLIC, is_published=True,
                                 analysis={k: {"headline": k, "caption": "c", "key_points": ["k"], "scene": "s"}
                                           for k in ("why", "how", "what")})
    DocumentHash.objects.create(sha256=sha, paper=paper)
    for order, kind in enumerate(("why", "how", "what"), start=1):
        panel = Panel(paper=paper, kind=kind, order=order, headline=kind, caption="c")
        panel.image.save(f"{paper.pk}-{kind}.svg", ContentFile(b"<svg/>"), save=True)
    return paper


@override_settings(MEDIA_ROOT=MEDIA, UPLOADS_PER_CLIENT_PER_DAY=3, MONTHLY_BUDGET_USD=500,
                   DRAWING_MODEL="claude-opus-5-5", DRAWING_EFFORT="high")
class RemovalTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def test_removed_paper_is_off_the_site_and_its_drawings_deleted(self):
        paper = make_paper()
        files = [p.image.path for p in paper.panels.all()]
        self.assertTrue(all(os.path.exists(f) for f in files))

        paper.remove()

        paper.refresh_from_db()
        self.assertFalse(paper.is_published)
        self.assertIsNotNone(paper.removed_at)
        self.assertFalse(any(os.path.exists(f) for f in files))
        self.assertFalse(any(p.image for p in paper.panels.all()))
        self.assertEqual(self.client.get(reverse("paper-detail", args=[paper.slug])).status_code, 404)
        self.assertEqual(self.client.get(reverse("paper-list")).json()["count"], 0)

    @mock.patch("papers.views.process_job.delay")
    @mock.patch("papers.views.turnstile.verify")
    def test_same_file_is_refused_before_any_work(self, verify, delay):
        data = make_pdf_bytes()
        make_paper(sha=hashlib.sha256(data).hexdigest()).remove()

        response = self.client.post(reverse("job-create"), {"file": upload(data), "turnstile_token": "t"})

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error_code"], "removed")
        self.assertFalse(Job.objects.exists())
        delay.assert_not_called()

    def run_parsing(self, sha: str) -> Job:
        job = Job(sha256=sha, size_bytes=1, page_count=2, client_hash="c")
        job.upload.save(f"{job.id}.pdf", ContentFile(make_pdf_bytes()), save=False)
        job.save()
        with (
            mock.patch("papers.pipeline.grobid.process_fulltext", return_value=make_tei()),
            mock.patch("papers.tasks.pipeline.run_classification") as classify,
            mock.patch("papers.pipeline.metadata.look_up", return_value=None),
        ):
            process_job.apply(args=[str(job.id)])
        job.refresh_from_db()
        job.classified = classify.called
        return job

    def test_another_copy_of_a_removed_paper_is_rejected_before_any_claude_call(self):
        paper = make_paper()
        paper.remove()

        job = self.run_parsing("b" * 64)

        self.assertEqual((job.status, job.error_code), (Job.Status.REJECTED, "removed"))
        self.assertFalse(job.classified)
        self.assertFalse(job.upload)  # the PDF is not kept
        paper.refresh_from_db()
        self.assertFalse(paper.is_published)
        # The new file is remembered too, so it is refused at upload next time.
        self.assertTrue(DocumentHash.objects.filter(sha256="b" * 64, paper=paper).exists())

    def test_paper_removed_while_being_drawn_is_not_published(self):
        paper = make_paper()
        Paper.objects.filter(pk=paper.pk).update(is_published=False)
        for panel in paper.panels.all():
            panel.image.delete(save=True)  # not drawn yet
        job = Job.objects.create(sha256="a" * 64, size_bytes=1, page_count=10, client_hash="c",
                                 paper=paper, status=Job.Status.ILLUSTRATING)

        def draw_then_get_removed(**kwargs):
            result = drawn()(**kwargs)
            Paper.objects.get(pk=paper.pk).remove()  # an admin acts mid-run
            return result

        with mock.patch("papers.pipeline.llm.parse", side_effect=draw_then_get_removed):
            process_job.apply(args=[str(job.id)])

        job.refresh_from_db()
        paper.refresh_from_db()
        self.assertEqual((job.status, job.error_code), (Job.Status.REJECTED, "removed"))
        self.assertFalse(paper.is_published)
        self.assertFalse(any(p.image for p in paper.panels.all()))  # the fresh drawings are gone too

    def test_allowed_again_paper_can_be_uploaded_again(self):
        paper = make_paper()
        paper.remove()
        paper.allow_again()

        job = self.run_parsing("b" * 64)

        self.assertIsNone(Paper.objects.get(pk=paper.pk).removed_at)
        self.assertEqual(job.status, Job.Status.CLASSIFYING)  # drawn anew
        self.assertTrue(job.classified)
        self.assertEqual(job.paper_id, paper.pk)

    def test_admin_removes_and_allows_again_but_cannot_delete(self):
        admin = User.objects.create_superuser("admin", "a@example.com", "pw")
        self.client.force_login(admin)
        paper = make_paper()
        url = reverse("admin:papers_paper_changelist")

        self.client.post(url, {"action": "remove_papers", "_selected_action": [paper.pk]})
        paper.refresh_from_db()
        self.assertIsNotNone(paper.removed_at)
        self.assertFalse(paper.is_published)

        self.client.post(url, {"action": "allow_papers_again", "_selected_action": [paper.pk]})
        paper.refresh_from_db()
        self.assertIsNone(paper.removed_at)

        page = self.client.get(url).content.decode()
        self.assertIn("Remove from Picstract", page)
        self.assertNotIn("delete_selected", page)
        self.assertEqual(self.client.get(reverse("admin:papers_paper_delete", args=[paper.pk])).status_code, 403)
