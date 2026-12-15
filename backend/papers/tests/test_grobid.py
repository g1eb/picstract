from unittest import mock

import requests
from django.test import SimpleTestCase

from papers import grobid
from papers.tei import parse_tei

from .tei_factory import make_tei


class ParseTeiTests(SimpleTestCase):
    def test_title_loses_trailing_footnote_marks(self):
        self.assertEqual(parse_tei(make_tei(title="Hybrid forecasting of geopolitical events †")).title,
                         "Hybrid forecasting of geopolitical events")
        self.assertEqual(parse_tei(make_tei(title="Results for COVID-19*")).title, "Results for COVID-19")

    def test_metadata(self):
        paper = parse_tei(make_tei(arxiv="arXiv:2403.00001v2"))
        self.assertEqual(paper.title, "Sleep Strengthens Spatial Memory in Adult Mice")
        self.assertEqual(paper.authors[0], {"first": "Ada", "last": "Lovelace"})
        self.assertEqual(len(paper.authors), 2)
        self.assertEqual(paper.year, 2024)
        self.assertEqual(paper.venue, "Journal of Sleep Research")
        self.assertEqual(paper.doi, "10.1000/sleep.2024.1")
        self.assertEqual(paper.arxiv_id, "2403.00001")
        self.assertEqual(paper.abstract, "We show that sleep helps memory.")

    def test_affiliations_misread_as_authors_are_dropped(self):
        tei = make_tei(authors=(("Ashish", "Vaswani"), ("Google", "Brain"), ("Noam", "Shazeer"),
                                ("Google", "Research"), ("Ada", "Brainard")))
        names = [a["last"] for a in parse_tei(tei).authors]
        self.assertEqual(names, ["Vaswani", "Shazeer", "Brainard"])

    def test_body(self):
        paper = parse_tei(make_tei())
        self.assertEqual([s.heading for s in paper.sections], ["Introduction", "Methods", "Results", "Discussion"])
        self.assertEqual(paper.sections[-1].paragraphs[-1], "A continuation paragraph without a heading.")
        self.assertGreater(paper.word_count, 1500)
        self.assertEqual([(f.kind, f.caption) for f in paper.figures], [
            ("figure", "Maze layout."), ("table", "Recall scores per group."),
        ])
        self.assertEqual(paper.reference_count, 5)

    def test_drop_cap_misread_as_heading_is_rejoined(self):
        tei = make_tei(sections=("B",)).replace("<p>Sleep deprivation", "<p>acteria and archaea. Sleep deprivation", 1)
        paper = parse_tei(tei)
        self.assertEqual(paper.sections[0].heading, "")
        self.assertTrue(paper.sections[0].paragraphs[0].startswith("Bacteria and archaea."))

    def test_private_use_characters_are_removed(self):
        tei = make_tei().replace("<p>Sleep deprivation", "<p>A ring of 42\uf0a0\u00b1\uf0a03 \u03bcas. Sleep deprivation", 1)
        paragraph = parse_tei(tei).sections[0].paragraphs[0]
        self.assertTrue(paragraph.startswith("A ring of 42\u00b13 \u03bcas."))

    def test_to_dict_is_json_ready(self):
        data = parse_tei(make_tei()).to_dict()
        self.assertEqual(data["sections"][0]["heading"], "Introduction")

    def test_rejects_entity_expansion(self):
        bomb = '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><x>&a;</x>'
        with self.assertRaises(Exception):
            parse_tei(bomb)


class ProcessFulltextTests(SimpleTestCase):
    def call_with(self, **kwargs):
        with mock.patch("papers.grobid.requests.post", **kwargs):
            return grobid.process_fulltext(b"%PDF-")

    def test_success(self):
        response = mock.Mock(status_code=200, text="<TEI/>")
        self.assertEqual(self.call_with(return_value=response), "<TEI/>")

    def test_busy_is_retryable(self):
        for status in (502, 503, 504):
            with self.assertRaises(grobid.GrobidUnavailable):
                self.call_with(return_value=mock.Mock(status_code=status))

    def test_connection_error_is_retryable(self):
        with self.assertRaises(grobid.GrobidUnavailable):
            self.call_with(side_effect=requests.ConnectionError("down"))

    def test_unprocessable_document(self):
        for status in (204, 400, 500):
            with self.assertRaises(grobid.GrobidRejected):
                self.call_with(return_value=mock.Mock(status_code=status))
