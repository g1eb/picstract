"""Recraft image generation: one call per panel illustration.

API reference: https://www.recraft.ai/docs/api-reference/endpoints
"""

import base64
from dataclasses import dataclass
from decimal import Decimal

import requests
from django.conf import settings

GENERATIONS_URL = "https://external.api.recraft.ai/v1/images/generations"
TIMEOUT_SECONDS = 120
USD_PER_UNIT = Decimal("0.001")  # Recraft bills in API units: $1 = 1,000 units

# USD per image, used only when a response doesn't report its units.
PRICES = {
    "recraftv4_1_flash_v2": Decimal("0.007"),
    "recraftv4_1": Decimal("0.035"),
    "recraftv4_1_vector": Decimal("0.08"),
}
MOST_EXPENSIVE = Decimal("0.30")  # Pro Vector, the dearest V4.1 variant

CONTENT_TYPES = {"webp": "image/webp", "png": "image/png", "svg": "image/svg+xml"}


class RecraftUnavailable(Exception):
    """Rate limited, server error or unreachable. Worth retrying later."""


class RecraftRefused(Exception):
    """Recraft's content filter rejected the prompt."""


class RecraftError(Exception):
    """Bad request, auth or billing problem. Needs a fix on our side, not a retry."""


@dataclass
class Image:
    data: bytes
    extension: str  # webp, png or svg
    cost_usd: Decimal


def _error_code(response: requests.Response) -> str:
    if "application/json" in response.headers.get("Content-Type", ""):
        try:
            return response.json().get("code") or ""
        except ValueError:
            pass
    return ""


def generate(prompt: str, *, model: str, size: str, image_format: str = "webp") -> Image:
    """Generate one image and return its bytes. Vector models always return SVG."""
    try:
        response = requests.post(
            GENERATIONS_URL,
            headers={"Authorization": f"Bearer {settings.RECRAFT_API_KEY}"},
            json={
                "prompt": prompt,
                "model": model,
                "size": size,
                "n": 1,
                "response_format": "b64_json",
                "image_format": image_format,
            },
            timeout=TIMEOUT_SECONDS,
        )
    except (requests.ConnectionError, requests.Timeout) as exc:
        raise RecraftUnavailable(str(exc)) from exc

    if response.status_code == 429 or response.status_code >= 500:
        raise RecraftUnavailable(f"{response.status_code}: {response.text[:200]}")
    if response.status_code != 200:
        code = _error_code(response)
        if code == "prompt_is_improper":
            raise RecraftRefused(code)
        raise RecraftError(f"{response.status_code} {code}: {response.text[:200]}")

    try:
        body = response.json()
        data = base64.b64decode(body["data"][0]["b64_json"])
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise RecraftError(f"Unexpected response: {response.text[:200]}") from exc

    units = body.get("credits")
    cost = Decimal(units) * USD_PER_UNIT if units is not None else PRICES.get(model, MOST_EXPENSIVE)
    extension = "svg" if data.lstrip()[:5] in (b"<svg ", b"<?xml") else image_format
    return Image(data=data, extension=extension, cost_usd=cost)
