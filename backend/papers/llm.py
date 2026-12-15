"""Shared Claude client, error mapping and cost accounting for the pipeline's model calls."""

import functools
from collections.abc import Callable
from decimal import Decimal

import anthropic

# USD per million tokens: (input, output, cache read). Output includes thinking tokens.
# Keep in sync with https://platform.claude.com/docs/en/about-claude/pricing
PRICES = {
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50"), Decimal("0.01")),
    "claude-sonnet-5-5": (Decimal("2.00"), Decimal("10.00"), Decimal("0.10")),
    "claude-opus-5-5": (Decimal("4.00"), Decimal("20.00"), Decimal("0.20")),
}
CACHE_WRITE_MULTIPLIER = Decimal("1.25")
MILLION = Decimal(1_000_000)


class LLMUnavailable(Exception):
    """Rate limited, overloaded or unreachable. Worth retrying later."""


class LLMRefused(Exception):
    """The model declined this document. Retrying won't help."""


class LLMError(Exception):
    """Unusable response or a request we built wrong. Needs a code fix, not a retry."""


@functools.cache
def get_client() -> anthropic.Anthropic:
    # Credentials come from ANTHROPIC_API_KEY, loaded from .env by settings.
    return anthropic.Anthropic(timeout=120, max_retries=2)


def cost_of(model: str, usage) -> Decimal:
    """Dollar cost of one response, from its usage block."""
    try:
        price_in, price_out, price_cache_read = PRICES[model]
    except KeyError:
        raise LLMError(f"No price configured for model {model!r}") from None
    cache_write = getattr(usage, "cache_creation_input_tokens", 0) or 0
    cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
    total = (
        usage.input_tokens * price_in
        + cache_write * price_in * CACHE_WRITE_MULTIPLIER
        + cache_read * price_cache_read
        + usage.output_tokens * price_out
    )
    return (total / MILLION).quantize(Decimal("0.000001"))


def parse(*, model: str, output_format, on_cost: Callable[[Decimal], None], **kwargs):
    """Structured messages.stream() call mapped onto the pipeline's retry / reject / fail split.

    `on_cost` is called with the dollar cost of every billed response, before any error is
    raised, so spend is recorded even when the answer turns out to be unusable.
    """
    if model not in PRICES:
        raise LLMError(f"No price configured for model {model!r}")
    try:
        # Streamed so long, high-effort answers don't hit the SDK's non-streaming time limit.
        with get_client().messages.stream(model=model, output_format=output_format, **kwargs) as stream:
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
    return response.parsed_output
