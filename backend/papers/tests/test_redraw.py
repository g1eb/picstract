import shutil
import tempfile
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.urls import reverse

from papers.llm import LLMRefused
from papers.models import Job, Panel, Paper
from papers.pipeline import start_redraw
from papers.tasks import process_job

from .test_illustration import drawn

MEDIA = tempfile.mkdtemp()


def make_paper() -> Paper:
    analysis = {"visual_style": "Warm lab."}
    for kind in ("why", "how", "what"):
        analysis[kind] = {"headline": kind, "caption": "c", "key_points": ["k"], "scene": f"A {kind} scene."}
    paper = Paper.objects.create(title="Sleep and memory", analysis=analysis, is_published=True)
    for order, kind in enumerate(("why", "how", "what"), start=1):
        panel = Panel(paper=paper, kind=kind, order=order, headline=kind, caption="c")
        panel.image.save(f"{paper.pk}-{kind}.svg", ContentFile(f"<svg>old {kind}</svg>".encode()), save=True)
    return paper


@override_settings(MEDIA_ROOT=MEDIA, MONTHLY_BUDGET_USD=500, DRAWING_MODEL="claude-opus-5-5", DRAWING_EFFORT="high")
class RedrawTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def start(self, paper, notes=""):
        with mock.patch("papers.tasks.process_job.delay") as delay, self.captureOnCommitCallbacks(execute=True):
            job = start_redraw(paper, notes)
        delay.assert_called_once_with(str(job.id))
        return job

    def run_job(self, job, **parse):
        with mock.patch("papers.pipeline.llm.parse", **parse) as call:
            process_job.apply(args=[str(job.id)])
        job.refresh_from_db()
        return job, call

    def images(self, paper):
        return {p.kind: p.image.read() for p in Panel.objects.filter(paper=paper)}

    def test_redraw_with_feedback_shows_the_current_drawings(self):
        paper = make_paper()
        job = self.start(paper, "  The researcher's left arm isn't attached.  ")
        self.assertEqual((job.status, job.redraw, job.redraw_notes),
                         (Job.Status.ILLUSTRATING, True, "The researcher's left arm isn't attached."))

        job, call = self.run_job(job, side_effect=drawn(cost=Decimal("0.3")))

        self.assertEqual(job.status, Job.Status.DONE)
        self.assertEqual(job.cost_usd, Decimal("0.3"))
        prompt = call.call_args.kwargs["messages"][0]["content"]
        self.assertIn("<feedback>\nThe researcher's left arm isn't attached.\n</feedback>", prompt)
        self.assertIn("<current_how>\n<svg>old how</svg>\n</current_how>", prompt)
        self.assertIn("Keep what works", prompt)
        paper.refresh_from_db()
        self.assertTrue(paper.is_published)
        self.assertIn(b'data-anim="bob"', self.images(paper)["why"])  # the new drawing

    def test_redraw_without_feedback_draws_fresh(self):
        job, call = self.run_job(self.start(make_paper()), side_effect=drawn())
        prompt = call.call_args.kwargs["messages"][0]["content"]
        self.assertEqual(job.status, Job.Status.DONE)
        self.assertNotIn("<current_", prompt)
        self.assertTrue(prompt.endswith("Draw the three panels."))

    def test_failed_redraw_keeps_the_old_drawings_up(self):
        paper = make_paper()
        job, _ = self.run_job(self.start(paper, "fix it"), side_effect=LLMRefused("no"))
        self.assertEqual(job.status, Job.Status.REJECTED)
        paper.refresh_from_db()
        self.assertTrue(paper.is_published)
        self.assertEqual(self.images(paper)["how"], b"<svg>old how</svg>")

    def test_unusable_drawings_keep_the_old_ones_too(self):
        paper = make_paper()
        job, _ = self.run_job(self.start(paper), side_effect=drawn(why="<svg>broken"))
        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(self.images(paper)["why"], b"<svg>old why</svg>")

    def test_refuses_when_it_cannot_start(self):
        paper = make_paper()
        self.start(paper)
        with self.assertRaisesMessage(ValueError, "already being processed"):
            start_redraw(paper)
        Job.objects.update(status=Job.Status.DONE)

        paper.remove()
        with self.assertRaisesMessage(ValueError, "up on the site"):
            start_redraw(paper)

        with override_settings(MONTHLY_BUDGET_USD=0):
            with self.assertRaisesMessage(ValueError, "budget"):
                start_redraw(make_paper())
        self.assertEqual(Job.objects.count(), 1)

    def test_admin_asks_for_feedback_then_queues_the_redraw(self):
        self.client.force_login(User.objects.create_superuser("admin", "a@example.com", "pw"))
        paper = make_paper()
        url = reverse("admin:papers_paper_changelist")

        page = self.client.post(url, {"action": "redraw_papers", "_selected_action": [paper.pk]})
        self.assertContains(page, "What should change?")
        self.assertContains(page, paper.title)
        self.assertFalse(Job.objects.exists())

        with mock.patch("papers.tasks.process_job.delay") as delay, self.captureOnCommitCallbacks(execute=True):
            done = self.client.post(url, {"action": "redraw_papers", "_selected_action": [paper.pk], "apply": "1",
                                          "notes": "Attach the arm."}, follow=True)
        self.assertContains(done, "Redrawing: Sleep and memory")
        job = Job.objects.get()
        self.assertEqual((job.paper, job.redraw_notes), (paper, "Attach the arm."))
        delay.assert_called_once()


