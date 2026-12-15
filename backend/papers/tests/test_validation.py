import hashlib

from django.test import SimpleTestCase, override_settings

from papers.validation import PdfValidationError, validate_pdf

from .factories import encrypt_pdf_bytes, make_pdf_bytes, upload


class ValidatePdfTests(SimpleTestCase):
    def assert_rejected(self, data: bytes, code: str):
        with self.assertRaises(PdfValidationError) as ctx:
            validate_pdf(upload(data))
        self.assertEqual(ctx.exception.code, code)

    def test_valid_pdf(self):
        data = make_pdf_bytes(pages=3)
        info = validate_pdf(upload(data))
        self.assertEqual(info.page_count, 3)
        self.assertEqual(info.size_bytes, len(data))
        self.assertEqual(info.sha256, hashlib.sha256(data).hexdigest())

    def test_file_position_is_reset(self):
        file = upload(make_pdf_bytes())
        validate_pdf(file)
        self.assertEqual(file.tell(), 0)

    def test_not_a_pdf(self):
        self.assert_rejected(b"<html>definitely not a pdf</html>" * 20, "not_pdf")

    def test_empty(self):
        self.assert_rejected(b"", "empty")

    def test_corrupt_pdf(self):
        self.assert_rejected(b"%PDF-1.4\n" + b"\x00garbage" * 200, "unreadable")

    def test_encrypted_pdf(self):
        self.assert_rejected(encrypt_pdf_bytes(make_pdf_bytes()), "encrypted")

    def test_owner_password_only_pdf_is_accepted(self):
        info = validate_pdf(upload(encrypt_pdf_bytes(make_pdf_bytes(), user_password="")))
        self.assertEqual(info.page_count, 2)

    def test_no_text_layer(self):
        self.assert_rejected(make_pdf_bytes(text="x"), "no_text")

    def test_page_pictures_with_a_publisher_stamp(self):
        # Pages that are pictures, with only a "Downloaded from ..." text line on each of them.
        stamp = "Downloaded from https://onlinelibrary.wiley.com/doi/10.1002/example. " * 5
        self.assert_rejected(make_pdf_bytes(pages=3, text="", stamp=stamp), "no_text")

    def test_running_footer_does_not_hide_real_text(self):
        info = validate_pdf(upload(make_pdf_bytes(pages=3, stamp="Journal of Examples 2023")))
        self.assertEqual(info.page_count, 3)

    @override_settings(MAX_PDF_PAGES=2)
    def test_too_many_pages(self):
        self.assert_rejected(make_pdf_bytes(pages=3), "too_many_pages")

    @override_settings(MAX_UPLOAD_MB=0)
    def test_too_large(self):
        self.assert_rejected(make_pdf_bytes(), "too_large")
