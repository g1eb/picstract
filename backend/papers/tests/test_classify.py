from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

import anthropic
import httpx2 as httpx
from django.test import TestCase

from papers.classify import Classification, build_outline, classification_request
from papers.models import Job, Paper
from papers.tasks import process_job
from papers.tei import parse_tei

from .tei_factory import make_tei

ACCEPT = {
    "article_type": "primary_research", "is_complete": True, "has_clear_why_how_what": True,
    "field": "Neuroscience", "reason": "This is a complete research article.",
}


def model_response(classification: dict | None = None, stop_reason="end_turn"):
    parsed = Classification(**classification) if classification else None
    return SimpleNamespace(
        stop_reason=stop_reason, parsed_output=parsed, stop_details=None, _request_id="req_1",
        usage=SimpleNamespace(input_tokens=3000, output_tokens=400,
                              cache_creation_input_tokens=0, cache_read_input_tokens=0),
    )


class OutlineTests(TestCase):
    def test_outline_has_structure_but_not_full_text(self):
        extracted = parse_tei(make_tei(words_per_section=2000)).to_dict()
        outline = build_outline(extracted)

        self.assertIn("Title: Sleep Strengthens Spatial Memory in Adult Mice", outline)
        self.assertIn("- Methods: ", outline)
        self.assertIn("table 1: Recall scores per group.", outline)
        self.assertLess(len(outline.split()), 1000)  # ~8,000 words of body text stay out

    def test_request_uses_low_effort_and_structured_output(self):
        request = classification_request(parse_tei(make_tei()).to_dict())
        self.assertEqual(request["output_config"], {"effort": "low"})
        self.assertIs(request["output_format"], Classification)
        self.assertTrue(request["messages"][0]["content"].startswith("<document_outline>"))


class ClassificationStageTests(TestCase):
    def make_job(self) -> Job:
        paper = Paper.objects.create(title="Sleep Strengthens Spatial Memory in Adult Mice")
        return Job.objects.create(
            sha256="a" * 64, size_bytes=1, page_count=10, client_hash="c", paper=paper,
            status=Job.Status.CLASSIFYING, extracted=parse_tei(make_tei()).to_dict(),
        )

    def run_job(self, job: Job, **parse_mock) -> Job:
        client = mock.Mock()
        client.messages.parse = mock.Mock(**parse_mock)
        with mock.patch("papers.llm.get_client", return_value=client):
            process_job.apply(args=[str(job.id)])
        job.refresh_from_db()
        self.client_mock = client
        return job

    def test_research_article_moves_on_to_analysis(self):
        job = self.run_job(self.make_job(), return_value=model_response(ACCEPT))

        self.assertEqual(job.status, Job.Status.ANALYZING)
        self.assertEqual(job.paper.field, "Neuroscience")
        self.assertEqual(job.classification["article_type"], "primary_research")
        self.assertEqual(job.cost_usd, Decimal("0.000500"))  # 3000 in + 400 out on Haiku
        self.assertEqual(self.client_mock.messages.parse.call_args.kwargs["model"], "claude-haiku-5-5")

    def test_unsuitable_documents_are_rejected_with_the_models_reason(self):
        cases = {
            "review": {**ACCEPT, "article_type": "narrative_review", "reason": "This is a review."},
            "fragment": {**ACCEPT, "is_complete": False, "reason": "Only part of the paper is here."},
            "unclear": {**ACCEPT, "has_clear_why_how_what": False, "reason": "No clear results."},
        }
        for name, answer in cases.items():
            with self.subTest(name):
                job = self.run_job(self.make_job(), return_value=model_response(answer))
                self.assertEqual(job.status, Job.Status.REJECTED)
                self.assertEqual(job.error_code, "not_suitable")
                self.assertEqual(job.error_message, answer["reason"])
                self.assertEqual(job.classification["article_type"], answer["article_type"])
                self.assertEqual(job.extracted, {})
                self.assertGreater(job.cost_usd, 0)

    def test_refusal_is_rejected_and_still_charged(self):
        job = self.run_job(self.make_job(), return_value=model_response(stop_reason="refusal"))
        self.assertEqual(job.status, Job.Status.REJECTED)
        self.assertEqual(job.error_code, "content_declined")
        self.assertGreater(job.cost_usd, 0)

    def test_overloaded_api_is_retried(self):
        error = anthropic.APIStatusError(
            "overloaded", body=None,
            response=httpx.Response(529, request=httpx.Request("POST", "https://api.anthropic.com")),
        )
        with mock.patch("papers.tasks.process_job.retry", side_effect=RuntimeError("retry")) as retry:
            job = self.run_job(self.make_job(), side_effect=error)
        retry.assert_called_once()
        self.assertEqual(job.status, Job.Status.CLASSIFYING)  # resumes here, no GROBID re-run

    def test_overloaded_api_fails_after_retries(self):
        error = anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))
        job = self.make_job()
        client = mock.Mock()
        client.messages.parse = mock.Mock(side_effect=error)
        with mock.patch("papers.llm.get_client", return_value=client):
            process_job.apply(args=[str(job.id)], retries=3)
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(job.error_code, "ai_unavailable")
