from decimal import Decimal
from unittest import mock

from django.test import TestCase

from papers.analysis import Analysis, render_paper
from papers.models import Job, Panel, Paper
from papers.tasks import process_job
from papers.tei import parse_tei

from . import fake_claude
from .analysis_factory import make_analysis, panel
from .tei_factory import make_tei


class RenderPaperTests(TestCase):
    def test_contains_every_section_in_full(self):
        extracted = parse_tei(make_tei(words_per_section=800)).to_dict()
        text = render_paper(extracted)
        for heading in ("## Abstract", "## Introduction", "## Methods", "## Results", "## Discussion",
                        "## Figure and table captions"):
            self.assertIn(heading, text)
        self.assertGreater(len(text.split()), 3200)  # the whole paper, not an excerpt


class AnalysisStageTests(TestCase):
    def make_job(self) -> Job:
        paper = Paper.objects.create(title="Sleep Strengthens Spatial Memory in Adult Mice")
        return Job.objects.create(
            sha256="a" * 64, size_bytes=1, page_count=10, client_hash="c", paper=paper,
            status=Job.Status.ANALYZING, extracted=parse_tei(make_tei()).to_dict(),
        )

    def run_job(self, job: Job, analysis: Analysis, **response_kwargs) -> Job:
        response_kwargs = {"input_tokens": 12_000, "output_tokens": 6000, **response_kwargs}
        self.fake = fake_claude.client(returns=fake_claude.response(analysis, **response_kwargs))
        with mock.patch("papers.llm.get_client", return_value=self.fake), \
                mock.patch("papers.tasks.pipeline.run_illustration"):
            process_job.apply(args=[str(job.id)])
        job.refresh_from_db()
        return job

    def test_verified_analysis_creates_panels(self):
        job = self.run_job(self.make_job(), make_analysis())

        self.assertEqual(job.status, Job.Status.ILLUSTRATING)
        self.assertEqual(job.extracted, {})  # full text no longer kept
        self.assertEqual(job.cost_usd, Decimal("0.168000"))  # 12k in + 6k out on Opus 5.5
        panels = list(job.paper.panels.values_list("kind", "order", "headline"))
        self.assertEqual(panels, [
            ("why", 1, "Does sleep help memory?"),
            ("how", 2, "Mazes, naps and no naps"),
            ("what", 3, "Rested mice remember more"),
        ])
        self.assertEqual(job.paper.analysis["model"], "claude-opus-5-5")
        self.assertIn("verification", job.paper.analysis)
        self.assertFalse(job.paper.is_published)  # needs illustrations first

    def test_request_sends_whole_paper_to_opus_at_high_effort(self):
        self.run_job(self.make_job(), make_analysis())
        kwargs = self.fake.beta.messages.stream.call_args.kwargs
        self.assertEqual(kwargs["model"], "claude-opus-5-5")
        self.assertEqual(kwargs["output_config"], {"effort": "high"})
        self.assertEqual(kwargs["fallbacks"], "default")
        self.assertIs(kwargs["output_format"], Analysis)
        content = kwargs["messages"][0]["content"]
        self.assertIn("## Methods", content)
        self.assertIn("## Discussion", content)

    def test_paper_declined_by_opus_is_served_by_the_fallback_model(self):
        job = self.run_job(self.make_job(), make_analysis(), model="claude-opus-5", iterations=[
            fake_claude.tokens(12_000, 0, model="claude-opus-5-5"),
            fake_claude.tokens(12_000, 6000, model="claude-opus-5", type="fallback_message"),
        ])
        self.assertEqual(job.status, Job.Status.ILLUSTRATING)
        self.assertEqual(job.paper.analysis["model"], "claude-opus-5")
        self.assertEqual(job.cost_usd, Decimal("0.258000"))  # 0.048 declined + 0.06 + 0.15 fallback

    def test_unverifiable_analysis_fails_but_is_charged(self):
        bad = make_analysis(how=panel(quote="The mice were taught to fly through a wind tunnel."))
        job = self.run_job(self.make_job(), bad)

        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(job.error_code, "analysis_unverified")
        self.assertGreater(job.cost_usd, 0)
        self.assertFalse(Panel.objects.exists())
