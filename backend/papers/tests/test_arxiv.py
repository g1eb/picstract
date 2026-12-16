from unittest import mock

import requests
from django.test import SimpleTestCase, override_settings

from papers.arxiv import ArxivPdfError, fetch_pdf


def reply(status=200, chunks=(b"%PDF-1.4 ...",)):
    response = mock.MagicMock(status_code=status)
    response.__enter__.return_value = response
    response.iter_content.return_value = iter(chunks)
    response.raise_for_status.side_effect = requests.HTTPError(str(status)) if status >= 400 else None
    return response


@override_settings(MAX_UPLOAD_MB=1)
class FetchPdfTests(SimpleTestCase):
    def fetch(self, response):
        with mock.patch("papers.arxiv.requests.get", **(
            {"side_effect": response} if isinstance(response, Exception) else {"return_value": response}
        )) as get:
            return fetch_pdf("1706.03762"), get

    def test_pdf_from_arxivs_export_mirror(self):
        pdf, get = self.fetch(reply(chunks=[b"%PDF-", b"rest"]))
        self.assertEqual(pdf, b"%PDF-rest")
        self.assertEqual(get.call_args.args[0], "https://export.arxiv.org/pdf/1706.03762")
        self.assertTrue(get.call_args.kwargs["stream"])

    def test_no_pdf(self):
        with self.assertRaises(ArxivPdfError) as caught:
            self.fetch(reply(404))
        self.assertEqual(caught.exception.code, "no_pdf")

    def test_too_large_stops_downloading(self):
        chunks = iter([b"x" * 600_000, b"x" * 600_000, AssertionError("read on")])
        with self.assertRaises(ArxivPdfError) as caught:
            self.fetch(reply(chunks=chunks))
        self.assertEqual(caught.exception.code, "too_large")

    def test_arxiv_down(self):
        for failure in (requests.ConnectionError("down"), reply(503)):
            with self.subTest(failure), self.assertRaises(ArxivPdfError) as caught:
                self.fetch(failure)
            self.assertEqual(caught.exception.code, "arxiv_unavailable")

    def test_too_slow(self):
        with mock.patch("papers.arxiv.time.monotonic", side_effect=[0, 61]), self.assertRaises(ArxivPdfError) as caught:
            self.fetch(reply())
        self.assertEqual(caught.exception.code, "arxiv_unavailable")
