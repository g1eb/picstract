import shutil
import tempfile
from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings

from papers.models import Job, Panel, Paper
from papers.pipeline import illustration_prompt
from papers.recraft import Image, RecraftRefused, RecraftUnavailable
from papers.tasks import process_job

MEDIA = tempfile.mkdtemp()


def image(data=b"img"):
    return Image(data=data, extension="webp", cost_usd=Decimal("0.007"))


@override_settings(MEDIA_ROOT=MEDIA, ILLUSTRATION_MODEL="recraftv4_1_flash_v2", ILLUSTRATION_SIZE="1:1")
class IllustrationStageTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def make_job(self) -> Job:
        paper = Paper.objects.create(
            title="Sleep Strengthens Spatial Memory in Adult Mice",
            analysis={"visual_style": "Warm night-time lab, purple and amber."},
        )
        for order, kind in enumerate(("why", "how", "what"), start=1):
            Panel.objects.create(paper=paper, kind=kind, order=order, headline=kind, caption="c",
                                 alt_text=f"A {kind} scene with a sleepy mouse.")
        return Job.objects.create(sha256="a" * 64, size_bytes=1, page_count=10, client_hash="c",
                                  paper=paper, status=Job.Status.ILLUSTRATING)

    def run_job(self, job, **generate):
        with mock.patch("papers.pipeline.recraft.generate", **generate) as gen:
            process_job.apply(args=[str(job.id)])
        job.refresh_from_db()
        return job, gen

    def test_draws_every_panel_and_publishes(self):
        job, gen = self.run_job(self.make_job(), return_value=image())
        self.assertEqual(job.status, Job.Status.DONE)
        self.assertEqual(job.cost_usd, Decimal("0.021"))
        self.assertTrue(job.paper.is_published)
        self.assertEqual(gen.call_count, 3)
        self.assertEqual(gen.call_args.kwargs, {"model": "recraftv4_1_flash_v2", "size": "1:1"})
        prompt = gen.call_args_list[0].args[0]
        self.assertIn("A why scene with a sleepy mouse.", prompt)
        self.assertIn("purple and amber", prompt)
        for panel in job.paper.panels.all():
            self.assertTrue(panel.image.name.startswith(f"panels/{job.paper.pk}-{panel.kind}-"))
            self.assertEqual(panel.image.read(), b"img")

    def test_retry_only_draws_missing_panels(self):
        # The second panel fails once; the retry (run inline by apply()) draws panels 2 and 3 only.
        job, gen = self.run_job(self.make_job(), side_effect=[image(), RecraftUnavailable("busy"), image(), image()])
        self.assertEqual(gen.call_count, 4)
        self.assertEqual(job.status, Job.Status.DONE)
        self.assertEqual(job.cost_usd, Decimal("0.021"))
        self.assertEqual(job.paper.panels.exclude(image="").count(), 3)

    def test_content_filter_fails_job_without_publishing(self):
        job, _ = self.run_job(self.make_job(), side_effect=RecraftRefused("prompt_is_improper"))
        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(job.error_code, "illustration_declined")
        self.assertFalse(job.paper.is_published)

    def test_prompt_forbids_text_in_images(self):
        prompt = illustration_prompt("style", "scene")
        self.assertTrue(prompt.startswith("scene"))
        self.assertIn("no text, letters, words, numbers", prompt)
