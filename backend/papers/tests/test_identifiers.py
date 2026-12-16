from django.test import SimpleTestCase

from papers.identifiers import arxiv_id_from_doi, arxiv_id_from_link, arxiv_year, doi_from_text, find_identifiers_in_text, publication_year, normalize_arxiv, normalize_doi, title_key


class NormalizeDoiTests(SimpleTestCase):
    def test_variants(self):
        for raw in ["10.1000/ABC.123", "https://doi.org/10.1000/abc.123", "doi:10.1000/abc.123.", " 10.1000/abc.123) "]:
            self.assertEqual(normalize_doi(raw), "10.1000/abc.123", raw)

    def test_invalid(self):
        self.assertIsNone(normalize_doi(None))
        self.assertIsNone(normalize_doi("not a doi"))


class NormalizeArxivTests(SimpleTestCase):
    def test_variants(self):
        for raw in ["arXiv:1706.03762v7", "1706.03762", "arxiv 1706.03762v1", "ARXIV:1706.03762"]:
            self.assertEqual(normalize_arxiv(raw), "1706.03762", raw)

    def test_invalid(self):
        self.assertIsNone(normalize_arxiv("hep-th/9901001x"))
        self.assertIsNone(normalize_arxiv(""))


class FindIdentifiersTests(SimpleTestCase):
    def test_finds_arxiv_stamp_and_single_doi(self):
        text = "arXiv:2401.01234v2 [cs.LG] 3 Jan 2024 ... https://doi.org/10.1145/12345.678"
        self.assertEqual(find_identifiers_in_text(text), ("10.1145/12345.678", "2401.01234"))

    def test_ambiguous_dois_are_ignored(self):
        text = "see 10.1000/one and 10.1000/two"
        self.assertEqual(find_identifiers_in_text(text), (None, None))


class TitleKeyTests(SimpleTestCase):
    def test_ignores_case_accents_and_punctuation(self):
        self.assertEqual(
            title_key("Attention Is All You Need!", "Vaswani"),
            title_key("attention is all you need", "VASWANI"),
        )
        self.assertEqual(title_key("Études sur la mémoire du sommeil", "Ré"), "etudessurlamemoiredusommeil:re")

    def test_short_titles_have_no_key(self):
        self.assertEqual(title_key("Results", "Smith"), "")


class ArxivYearTests(SimpleTestCase):
    def test_year_from_id(self):
        self.assertEqual(arxiv_year("1706.03762"), 2017)
        self.assertEqual(arxiv_year("2401.01234"), 2024)
        self.assertIsNone(arxiv_year(None))


class PublicationYearTests(SimpleTestCase):
    def test_keeps_a_plausible_year(self):
        self.assertEqual(publication_year(2019, "The Astrophysical Journal Letters", 2026), 2019)

    def test_ignores_download_stamp(self):
        page = "Downloaded from https://www.science.org on December 14, 2026 ... Bacteria and archaea"
        self.assertIsNone(publication_year(2026, page, 2026))

    def test_falls_back_to_published_line(self):
        page = "Downloaded from https://x.org on May 2, 2026. Received: 11 May 2021 Accepted: 12 July 2021 Published online: 15 July 2021"
        self.assertEqual(publication_year(2026, page, 2026), 2021)
        self.assertEqual(publication_year(None, "Received 21 January 2016; published 11 February 2016", 2026), 2016)
        self.assertEqual(publication_year(None, "Received: 3 March 2020", 2026), 2020)

    def test_rejects_future_years(self):
        self.assertIsNone(publication_year(2031, "", 2026))


class ArxivIdFromLinkTests(SimpleTestCase):
    def test_links_people_share(self):
        for text in [
            "https://arxiv.org/abs/1706.03762",
            "https://arxiv.org/abs/1706.03762v7",
            "http://www.arxiv.org/abs/1706.03762/",
            "https://arxiv.org/pdf/1706.03762",
            "https://arxiv.org/pdf/1706.03762v7.pdf",
            "https://arxiv.org/html/1706.03762v7",
            "https://export.arxiv.org/abs/1706.03762?context=cs",
            "arxiv.org/abs/1706.03762#S3",
            "  arXiv:1706.03762v2 ",
            "1706.03762",
        ]:
            with self.subTest(text):
                self.assertEqual(arxiv_id_from_link(text), "1706.03762")

    def test_five_digit_ids(self):
        self.assertEqual(arxiv_id_from_link("https://arxiv.org/abs/2401.01234"), "2401.01234")

    def test_not_arxiv(self):
        for text in [
            "",
            "https://example.com/abs/1706.03762",
            "https://arxiv.org.evil.example/abs/1706.03762",
            "https://doi.org/10.1000/abc",
            "https://arxiv.org/abs/hep-th/9901001",
            "https://arxiv.org/list/cs.AI/recent",
            "attention is all you need",
        ]:
            with self.subTest(text):
                self.assertIsNone(arxiv_id_from_link(text))


class DoiFromTextTests(SimpleTestCase):
    def test_dois_people_share(self):
        for text in [
            "10.1103/PhysRevLett.116.061102",
            " doi:10.1103/PhysRevLett.116.061102 ",
            "DOI: 10.1103/PhysRevLett.116.061102",
            "https://doi.org/10.1103/PhysRevLett.116.061102",
            "http://dx.doi.org/10.1103/PhysRevLett.116.061102",
            "doi.org/10.1103/PhysRevLett.116.061102.",
        ]:
            with self.subTest(text):
                self.assertEqual(doi_from_text(text), "10.1103/physrevlett.116.061102")

    def test_not_a_doi(self):
        for text in ["", "https://example.com/10.1103/x", "1706.03762", "https://arxiv.org/abs/1706.03762", "10.1103"]:
            with self.subTest(text):
                self.assertIsNone(doi_from_text(text))

    def test_arxiv_issued_doi(self):
        self.assertEqual(arxiv_id_from_doi("10.48550/arxiv.1706.03762"), "1706.03762")
        self.assertEqual(arxiv_id_from_doi(doi_from_text("https://doi.org/10.48550/arXiv.2401.01234")), "2401.01234")
        self.assertIsNone(arxiv_id_from_doi("10.1103/physrevlett.116.061102"))
