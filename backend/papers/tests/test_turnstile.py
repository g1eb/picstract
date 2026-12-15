from unittest import mock

import requests
from django.test import SimpleTestCase, override_settings

from papers import turnstile


def reply(body):
    response = mock.Mock()
    response.json.return_value = body
    return response


@override_settings(TURNSTILE_SECRET_KEY="secret")
class VerifyTests(SimpleTestCase):
    def verify(self, *replies, token="tok"):
        with mock.patch("papers.turnstile.requests.post", side_effect=replies) as post:
            turnstile.verify(token, "203.0.113.7")
        return post

    def test_success_sends_secret_token_and_ip(self):
        post = self.verify(reply({"success": True, "action": "upload"}))
        data = post.call_args.kwargs["data"]
        self.assertEqual((data["secret"], data["response"], data["remoteip"]), ("secret", "tok", "203.0.113.7"))
        self.assertEqual(post.call_args.args[0], turnstile.SITEVERIFY_URL)

    def test_test_keys_return_no_action(self):
        self.verify(reply({"success": True, "hostname": "example.com", "error-codes": []}))

    def test_rejections(self):
        for body in (
            {"success": False, "error-codes": ["invalid-input-response"]},
            {"success": False, "error-codes": ["timeout-or-duplicate"]},
            {"success": True, "action": "login"},
        ):
            with self.subTest(body=body), self.assertRaises(turnstile.VerificationFailed):
                self.verify(reply(body))

    def test_missing_or_oversized_token_is_rejected_without_a_call(self):
        for token in (None, "", "x" * 2049):
            with self.subTest(length=len(token or "")), self.assertRaises(turnstile.VerificationFailed):
                post = self.verify(token=token)
                post.assert_not_called()

    def test_retries_once_with_the_same_idempotency_key(self):
        post = self.verify(requests.ConnectionError("down"), reply({"success": True}))
        keys = {c.kwargs["data"]["idempotency_key"] for c in post.call_args_list}
        self.assertEqual((post.call_count, len(keys)), (2, 1))

    def test_unreachable_fails_closed(self):
        for replies in (
            (requests.Timeout("slow"), requests.Timeout("slow")),
            (reply({"success": False, "error-codes": ["internal-error"]}),) * 2,
            (reply({"success": False, "error-codes": ["invalid-input-secret"]}),),
        ):
            with self.subTest(replies=replies), self.assertRaises(turnstile.VerificationUnavailable):
                self.verify(*replies)
