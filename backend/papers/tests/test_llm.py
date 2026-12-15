from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

import anthropic
import httpx2 as httpx
from django.test import SimpleTestCase

from papers import llm

from . import fake_claude


def usage(input_tokens=0, output_tokens=0, cache_write=0, cache_read=0):
    return SimpleNamespace(
        input_tokens=input_tokens, output_tokens=output_tokens,
        cache_creation_input_tokens=cache_write, cache_read_input_tokens=cache_read,
    )


def response(stop_reason="end_turn", parsed="ok", stop_details=None, **usage_kwargs):
    return SimpleNamespace(
        stop_reason=stop_reason, parsed_output=parsed, stop_details=stop_details,
        usage=usage(**usage_kwargs), _request_id="req_1",
    )


def api_status_error(cls, status):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls("error", response=httpx.Response(status, request=request), body=None)


class CostTests(SimpleTestCase):
    def test_haiku_cost(self):
        cost = llm.cost_of("claude-haiku-5-5", usage(input_tokens=4000, output_tokens=1000))
        self.assertEqual(cost, Decimal("0.000900"))

    def test_opus_cost_with_cache(self):
        cost = llm.cost_of(
            "claude-opus-5-5",
            usage(input_tokens=20_000, output_tokens=8000, cache_write=4000, cache_read=10_000),
        )
        # 0.08 input + 0.02 cache write + 0.002 cache read + 0.16 output
        self.assertEqual(cost, Decimal("0.262000"))

    def test_fallback_attempts_are_each_priced_at_their_model(self):
        u = usage(input_tokens=1, output_tokens=1)  # top-level covers only the final attempt
        u.iterations = [
            fake_claude.tokens(10_000, 0, model="claude-opus-5-5"),  # declined
            fake_claude.tokens(10_000, 4000, model="claude-opus-5", type="fallback_message"),
        ]
        # 0.04 declined input on Opus 5.5 + 0.05 input and 0.10 output on Opus 5
        self.assertEqual(llm.cost_of("claude-opus-5-5", u), Decimal("0.190000"))

    def test_unpriced_fallback_model_is_charged_at_the_highest_rate(self):
        u = usage()
        u.iterations = [fake_claude.tokens(1_000_000, 0, model="claude-opus-9")]
        self.assertEqual(llm.cost_of("claude-opus-5-5", u), Decimal("5.000000"))

    def test_unknown_model(self):
        with self.assertRaises(llm.LLMError):
            llm.cost_of("claude-unknown", usage())


class ParseTests(SimpleTestCase):
    def call(self, return_value=None, side_effect=None):
        charged = []
        client = fake_claude.client(returns=return_value, raises=side_effect)
        with mock.patch("papers.llm.get_client", return_value=client):
            try:
                return llm.parse(model="claude-haiku-5-5", output_format=dict, on_cost=charged.append), charged
            except Exception as exc:
                exc.charged = charged
                raise

    def test_success_charges_and_returns_parsed_output(self):
        result, charged = self.call(return_value=response(input_tokens=1000, output_tokens=100))
        self.assertEqual(result.parsed, "ok")
        self.assertEqual(result.model, "claude-haiku-5-5")
        self.assertEqual(charged, [Decimal("0.000150")])

    def test_refusal_is_charged_then_raised(self):
        with self.assertRaises(llm.LLMRefused) as ctx:
            self.call(return_value=response(stop_reason="refusal", parsed=None, output_tokens=10,
                                            stop_details=SimpleNamespace(category="bio")))
        self.assertEqual(str(ctx.exception), "bio")
        self.assertEqual(len(ctx.exception.charged), 1)

    def test_truncated_response_is_an_error(self):
        with self.assertRaises(llm.LLMError):
            self.call(return_value=response(stop_reason="max_tokens", parsed=None))

    def test_retryable_errors(self):
        for exc in (
            api_status_error(anthropic.RateLimitError, 429),
            api_status_error(anthropic.InternalServerError, 500),
            api_status_error(anthropic.APIStatusError, 529),
            anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com")),
        ):
            with self.subTest(type(exc).__name__), self.assertRaises(llm.LLMUnavailable):
                self.call(side_effect=exc)

    def test_fallbacks_use_the_beta_endpoint_with_default_routing(self):
        client = fake_claude.client(returns=fake_claude.response("ok", model="claude-opus-5"))
        with mock.patch("papers.llm.get_client", return_value=client):
            result = llm.parse(model="claude-opus-5-5", output_format=dict, on_cost=lambda c: None,
                               fallbacks=True, max_tokens=10)
        kwargs = client.beta.messages.stream.call_args.kwargs
        self.assertEqual(kwargs["betas"], ["server-side-fallback-2026-07-01"])
        self.assertEqual(kwargs["fallbacks"], "default")
        client.messages.stream.assert_not_called()
        self.assertEqual(result.model, "claude-opus-5")

    def test_bad_request_is_not_retryable(self):
        with self.assertRaises(llm.LLMError):
            self.call(side_effect=api_status_error(anthropic.BadRequestError, 400))
