import base64
from decimal import Decimal
from unittest import mock

import requests
from django.test import SimpleTestCase, override_settings

from papers import recraft

PNG = b"\x89PNG\r\n\x1a\nfake"


def http(status=200, json_body=None, text="", content_type="application/json"):
    response = mock.Mock(status_code=status, text=text, headers={"Content-Type": content_type})
    response.json.return_value = json_body
    return response


def ok(data=PNG, credits=7):
    body = {"created": 1, "data": [{"image_id": "i1", "b64_json": base64.b64encode(data).decode()}]}
    if credits is not None:
        body["credits"] = credits
    return http(json_body=body)


@override_settings(RECRAFT_API_KEY="test-key")
class GenerateTests(SimpleTestCase):
    def call(self, response=None, side_effect=None, model="recraftv4_1_flash_v2"):
        with mock.patch("papers.recraft.requests.post", return_value=response, side_effect=side_effect) as post:
            result = recraft.generate("a cat", model=model, size="1:1")
        return result, post

    def test_request_and_result(self):
        image, post = self.call(ok())
        self.assertEqual(image.data, PNG)
        self.assertEqual(image.extension, "webp")
        self.assertEqual(image.cost_usd, Decimal("0.007"))
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(kwargs["json"]["model"], "recraftv4_1_flash_v2")
        self.assertEqual(kwargs["json"]["response_format"], "b64_json")

    def test_cost_falls_back_to_price_table(self):
        image, _ = self.call(ok(credits=None), model="recraftv4_1_vector")
        self.assertEqual(image.cost_usd, Decimal("0.08"))

    def test_svg_output_is_detected(self):
        image, _ = self.call(ok(data=b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'))
        self.assertEqual(image.extension, "svg")

    def test_retryable_failures(self):
        for kwargs in (
            {"response": http(429, {"code": "rate_limit_exceeded"})},
            {"response": http(500, text="internal error", content_type="text/plain")},
            {"side_effect": requests.ConnectionError("down")},
            {"side_effect": requests.Timeout("slow")},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(recraft.RecraftUnavailable):
                self.call(**kwargs)

    def test_content_filter(self):
        with self.assertRaises(recraft.RecraftRefused):
            self.call(http(400, {"code": "prompt_is_improper", "message": ""}))

    def test_permanent_failures(self):
        for response in (
            http(400, {"code": "not_enough_credits", "message": ""}),
            http(401, text="request unauthorized", content_type="text/plain"),
            http(200, {"data": []}),
        ):
            with self.subTest(status=response.status_code), self.assertRaises(recraft.RecraftError):
                self.call(response)
