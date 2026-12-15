"""Cloudflare Turnstile: proof that an upload came from a person in a real browser.

https://developers.cloudflare.com/turnstile/get-started/server-side-validation/
"""

import logging
import uuid

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
TIMEOUT_SECONDS = 10
ATTEMPTS = 2
MAX_TOKEN_LENGTH = 2048
ACTION = "upload"  # must match the widget's action in the frontend


class VerificationFailed(Exception):
    """Missing, invalid, expired or reused token."""


class VerificationUnavailable(Exception):
    """Cloudflare couldn't be reached. Uploads are refused until it can: we fail closed."""


def verify(token: str | None, remote_ip: str | None = None) -> None:
    """Raise unless Cloudflare confirms the token. Each token can be redeemed only once."""
    if not token or len(token) > MAX_TOKEN_LENGTH:
        raise VerificationFailed("missing-input-response")

    payload = {"secret": settings.TURNSTILE_SECRET_KEY, "response": token, "idempotency_key": str(uuid.uuid4())}
    if remote_ip:
        payload["remoteip"] = remote_ip

    result = None
    for _ in range(ATTEMPTS):  # the idempotency key makes a retry safe
        try:
            response = requests.post(SITEVERIFY_URL, data=payload, timeout=TIMEOUT_SECONDS)
            result = response.json()
        except (requests.RequestException, ValueError) as exc:
            logger.warning("Turnstile siteverify failed: %s", exc)
            continue
        if "internal-error" not in result.get("error-codes", []):
            break
    else:
        raise VerificationUnavailable("siteverify unreachable")

    if not result.get("success"):
        codes = result.get("error-codes", [])
        if any(code in ("missing-input-secret", "invalid-input-secret") for code in codes):
            logger.error("Turnstile secret key is missing or invalid: %s", codes)
            raise VerificationUnavailable("misconfigured")
        raise VerificationFailed(",".join(codes) or "failed")
    # Test keys return no action; real keys do, and a token minted for another action is refused.
    if result.get("action") not in (None, ACTION):
        raise VerificationFailed(f"unexpected action {result.get('action')!r}")
