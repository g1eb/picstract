"""Shared Claude client, error mapping and cost accounting for the pipeline's model calls."""

import functools
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import anthropic

# USD per million tokens: (input, output, cache read). Output includes thinking tokens.
# Keep in sync with https://platform.claude.com/docs/en/about-claude/pricing
PRICES = {
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50"), Decimal("0.01")),
    "claude-sonnet-5-5": (Decimal("2.00"), Decimal("10.00"), Decimal("0.10")),
    "claude-opus-5-5": (Decimal("4.00"), Decimal("20.00"), Decimal("0.20")),
    # Possible server-side fallback targets for Opus 5.5
    "claude-opus-5": (Decimal("5.00"), Decimal("25.00"), Decimal("0.50")),
    "claude-opus-4-8": (Decimal("5.00"), Decimal("25.00"), Decimal("0.50")),
}
# A model we have no price for (e.g. a new fallback target) is charged at the dearest known rate.
MOST_EXPENSIVE = max(PRICES.values())
CACHE_WRITE_MULTIPLIER = Decimal("1.25")
MILLION = Decimal(1_000_000)

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMUnavailable(Exception):
    """Rate limited, overloaded or unreachable. Worth retrying later."""


class LLMRefused(Exception):
    """The model declined this document. Retrying won't help."""


class LLMError(Exception):
    """Unusable response or a request we built wrong. Needs a code fix, not a retry."""


@dataclass
class Result:
    parsed: Any
    model: str  # the model that produced the answer, which differs from the request after a fallback


@functools.cache
def get_client() -> anthropic.Anthropic:
    # Credentials come from ANTHROPIC_API_KEY, loaded from .env by settings.
    return anthropic.Anthropic(timeout=120, max_retries=2)


def _tokens_cost(model: str, tokens) -> Decimal:
    price_in, price_out, price_cache_read = PRICES.get(model, MOST_EXPENSIVE)
    return (
        tokens.input_tokens * price_in
        + (getattr(tokens, "cache_creation_input_tokens", 0) or 0) * price_in * CACHE_WRITE_MULTIPLIER
        + (getattr(tokens, "cache_read_input_tokens", 0) or 0) * price_cache_read
        + tokens.output_tokens * price_out
    )


def cost_of(model: str, usage) -> Decimal:
    """Dollar cost of one response. With server-side fallbacks, `usage.iterations` lists every
    attempt (declined and serving) with its own model; top-level usage covers only the last."""
    if model not in PRICES:
        raise LLMError(f"No price configured for model {model!r}")
    iterations = getattr(usage, "iterations", None)
    if iterations:
        total = sum((_tokens_cost(getattr(it, "model", None) or model, it) for it in iterations), Decimal(0))
    else:
        total = _tokens_cost(model, usage)
    return (total / MILLION).quantize(Decimal("0.000001"))


def parse(*, model: str, output_format, on_cost: Callable[[Decimal], None], fallbacks: bool = False, **kwargs) -> Result:
    """Structured, streamed Claude call mapped onto the pipeline's retry / reject / fail split.

    `on_cost` is called with the dollar cost of every billed response, before any error is
    raised, so spend is recorded even when the answer turns out to be unusable.

    `fallbacks=True` lets the API re-run a request its safety classifiers decline on the model
    Anthropic recommends for that category, inside the same call. Benign papers in biology or
    security occasionally trip those classifiers.
    """
    if model not in PRICES:
        raise LLMError(f"No price configured for model {model!r}")
    client = get_client()
    if fallbacks:
        stream_call = client.beta.messages.stream
        kwargs = {**kwargs, "betas": [FALLBACK_BETA], "fallbacks": "default"}
    else:
        stream_call = client.messages.stream
    try:
        # Streamed so long, high-effort answers don't hit the SDK's non-streaming time limit.
        with stream_call(model=model, output_format=output_format, **kwargs) as stream:
            response = stream.get_final_message()
    except (anthropic.RateLimitError, anthropic.APIConnectionError, anthropic.InternalServerError) as exc:
        raise LLMUnavailable(str(exc)) from exc
    except anthropic.APIStatusError as exc:
        if exc.status_code in (502, 503, 504, 529):
            raise LLMUnavailable(str(exc)) from exc
        raise LLMError(f"{exc.status_code}: {exc.message}") from exc

    on_cost(cost_of(model, response.usage))

    if response.stop_reason == "refusal":
        category = getattr(response.stop_details, "category", None) if response.stop_details else None
        raise LLMRefused(category or "refused")
    if response.stop_reason == "max_tokens" or response.parsed_output is None:
        raise LLMError(f"Unusable response (stop_reason={response.stop_reason}, request={response._request_id})")
    return Result(parsed=response.parsed_output, model=getattr(response, "model", None) or model)
