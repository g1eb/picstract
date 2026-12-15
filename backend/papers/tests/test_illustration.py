import shutil
import tempfile
from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings

from papers.drawing import Drawings, drawing_request, system_prompt
from papers.llm import LLMRefused, LLMUnavailable, Result
from papers.models import Job, Panel, Paper
from papers.tasks import process_job

MEDIA = tempfile.mkdtemp()


def svg(colour="#f7c24b", shapes=12):
    circles = "".join(f'<circle cx="{20 + i * 10}" cy="200" r="8" fill="{colour}"/>' for i in range(shapes))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"><g data-anim="bob">{circles}</g></svg>'


def drawn(why=None, cost=Decimal("0.4")):
    def parse(*, on_cost, **kwargs):
        on_cost(cost)
        return Result(Drawings(cast="A round mouse in a blue cap.", why=why or svg(), how=svg("#8fd0ea"),
                               what=svg("#8fcc6b")), "claude-opus-5-5")
    return parse


@override_settings(MEDIA_ROOT=MEDIA, DRAWING_MODEL="claude-opus-5-5", DRAWING_EFFORT="high")
class IllustrationStageTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def make_job(self) -> Job:
        analysis = {"visual_style": "Warm night-time lab, purple and amber."}
        for kind in ("why", "how", "what"):
            analysis[kind] = {"headline": f"{kind} headline", "caption": "c", "key_points": ["k"],
                              "scene": f"A {kind} scene with a sleepy mouse."}
        paper = Paper.objects.create(title="Sleep Strengthens Spatial Memory in Adult Mice", analysis=analysis)
        for order, kind in enumerate(("why", "how", "what"), start=1):
            Panel.objects.create(paper=paper, kind=kind, order=order, headline=kind, caption="c")
        return Job.objects.create(sha256="a" * 64, size_bytes=1, page_count=10, client_hash="c",
                                  paper=paper, status=Job.Status.ILLUSTRATING)

    def run_job(self, job, **parse):
        with mock.patch("papers.pipeline.llm.parse", **parse) as call:
            process_job.apply(args=[str(job.id)])
        job.refresh_from_db()
        return job, call

    def test_draws_all_panels_in_one_call_and_publishes(self):
        job, call = self.run_job(self.make_job(), side_effect=drawn())
        self.assertEqual(job.status, Job.Status.DONE)
        self.assertEqual(job.cost_usd, Decimal("0.4"))
        self.assertTrue(job.paper.is_published)
        self.assertEqual(call.call_count, 1)
        kwargs = call.call_args.kwargs
        self.assertEqual(kwargs["model"], "claude-opus-5-5")
        self.assertEqual(kwargs["output_config"], {"effort": "high"})
        self.assertTrue(kwargs["fallbacks"])
        self.assertIn("A how scene with a sleepy mouse.", kwargs["messages"][0]["content"])
        self.assertEqual(job.paper.analysis["drawing"]["cast"], "A round mouse in a blue cap.")
        for panel in job.paper.panels.all():
            self.assertTrue(panel.image.name.startswith(f"panels/{job.paper.pk}-{panel.kind}-"))
            self.assertTrue(panel.image.name.endswith(".svg"))
            self.assertIn(b'data-anim="bob"', panel.image.read())

    def test_unusable_drawing_is_drawn_again_once(self):
        job, call = self.run_job(self.make_job(), side_effect=[drawn(why="<svg>broken")(on_cost=lambda c: None),
                                                               drawn()(on_cost=lambda c: None)])
        self.assertEqual(call.call_count, 2)
        self.assertEqual(job.status, Job.Status.DONE)

    def test_twice_unusable_fails_without_publishing(self):
        job, call = self.run_job(self.make_job(), side_effect=drawn(why=svg(shapes=2)))
        self.assertEqual(call.call_count, 2)
        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(job.error_code, "illustration_failed")
        self.assertFalse(job.paper.is_published)
        self.assertEqual(job.cost_usd, Decimal("0.8"))

    def test_busy_service_is_retried(self):
        job, call = self.run_job(self.make_job(), side_effect=[LLMUnavailable("busy"), drawn()(on_cost=lambda c: None)])
        self.assertEqual(call.call_count, 2)
        self.assertEqual(job.status, Job.Status.DONE)

    def test_refusal_rejects_without_publishing(self):
        job, _ = self.run_job(self.make_job(), side_effect=LLMRefused("bio"))
        self.assertEqual(job.status, Job.Status.REJECTED)
        self.assertFalse(job.paper.is_published)


class DrawingPromptTests(TestCase):
    def test_prompt_forbids_text_and_lists_every_motion(self):
        prompt = system_prompt()
        self.assertIn("Absolutely no text", prompt)
        self.assertIn("- twinkle:", prompt)
        self.assertNotIn("{motions}", prompt)

    def test_request_carries_each_panel(self):
        analysis = {"visual_style": "Seaside", "why": {"headline": "H1", "scene": "S1", "key_points": ["p"]}}
        request = drawing_request(analysis, "A Paper")
        self.assertIn("Paper: A Paper", request)
        self.assertIn("Headline: H1", request)
        self.assertIn("Scene brief: S1", request)


@override_settings(MEDIA_ROOT=MEDIA, DRAWING_MODEL="claude-opus-5-5", DRAWING_EFFORT="high")
class RedrawCommandTests(TestCase):
    def test_redraws_a_published_paper_and_records_the_spend(self):
        job = IllustrationStageTests.make_job(self)
        with mock.patch("papers.pipeline.llm.parse", side_effect=drawn()):
            process_job.apply(args=[str(job.id)])
        paper = Paper.objects.get(pk=job.paper_id)
        before = {p.kind: p.image.name for p in paper.panels.all()}

        from io import StringIO

        from django.core.management import call_command
        out = StringIO()
        with mock.patch("papers.pipeline.llm.parse", side_effect=drawn()) as call:
            call_command("redraw_panels", paper.slug, stdout=out)
        self.assertEqual(call.call_count, 1)
        after = {p.kind: p.image.name for p in paper.panels.all()}
        self.assertTrue(all(before[k] != after[k] for k in before))
        self.assertIn("done, $0.4", out.getvalue())
        redraw = Job.objects.get(client_hash="redraw")
        self.assertEqual(redraw.status, Job.Status.DONE)
