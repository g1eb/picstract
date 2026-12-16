from unittest import mock

import requests
from django.test import SimpleTestCase

from papers.metadata import Metadata, find_arxiv_id, look_up, matches_page

HIGGS_TITLE = "Observation of a new particle in the search for the Standard Model Higgs boson with the ATLAS detector at the LHC"
HIGGS_DOI = "10.1016/j.physletb.2012.08.020"

ARXIV_FEED = f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/1207.7214v2</id>
    <published>2012-07-31T17:59:53Z</published>
    <title>Observation of a new particle in the search for the Standard Model Higgs
  boson with the ATLAS detector at the LHC</title>
    <author><name>G. Aad</name></author>
    <author><name>T. Abajyan</name></author>
    <arxiv:doi>{HIGGS_DOI}</arxiv:doi>
    <arxiv:journal_ref>Phys.Lett. B716 (2012) 1-29</arxiv:journal_ref>
  </entry>
</feed>"""

ARXIV_UNKNOWN = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry><id>http://arxiv.org/api/errors#incorrect_id_format_for_9999.99999</id><title>Error</title></entry>
</feed>"""

CROSSREF_WORK = {
    "message": {
        "DOI": "10.1016/J.PHYSLETB.2012.08.020",
        "title": [HIGGS_TITLE],
        "author": [{"given": "G.", "family": "Aad"}, {"name": "ATLAS Collaboration"}],
        "issued": {"date-parts": [[2012, 9]]},
        "container-title": ["Physics Letters B"],
    }
}


def reply(status=200, *, text="", json=None):
    response = mock.Mock(status_code=status, content=text.encode())
    response.json.return_value = json
    response.raise_for_status.side_effect = requests.HTTPError(str(status)) if status >= 400 else None
    return response


class LookUpTests(SimpleTestCase):
    def look_up(self, *replies, doi=None, arxiv_id=None):
        with mock.patch("papers.metadata.requests.get", side_effect=replies) as get, self.assertNoLogs(level="ERROR"):
            found = look_up(doi, arxiv_id)
        return found, get

    def test_arxiv_supplies_the_doi_and_crossref_the_published_details(self):
        found, get = self.look_up(reply(text=ARXIV_FEED), reply(json=CROSSREF_WORK), arxiv_id="1207.7214")

        self.assertEqual(found, Metadata(
            title=HIGGS_TITLE,
            authors=[{"first": "G.", "last": "Aad"}, {"first": "", "last": "ATLAS Collaboration"}],
            year=2012,
            venue="Physics Letters B",
            doi=HIGGS_DOI,
        ))
        self.assertEqual(get.call_args_list[0].kwargs["params"]["id_list"], "1207.7214")
        self.assertEqual(get.call_args_list[1].args[0], f"https://api.crossref.org/works/{HIGGS_DOI}")

    def test_arxiv_alone_when_there_is_no_doi(self):
        feed = ARXIV_FEED.replace(f"<arxiv:doi>{HIGGS_DOI}</arxiv:doi>", "")
        found, get = self.look_up(reply(text=feed), arxiv_id="1207.7214")

        self.assertEqual(found.title, HIGGS_TITLE)  # line break and indent folded away
        self.assertEqual(found.authors[0], {"first": "G.", "last": "Aad"})
        self.assertEqual((found.year, found.venue, found.doi), (2012, "", None))
        self.assertEqual(get.call_count, 1)

    def test_crossref_alone_for_a_doi(self):
        found, get = self.look_up(reply(json=CROSSREF_WORK), doi=HIGGS_DOI)
        self.assertEqual((found.title, found.venue, found.doi), (HIGGS_TITLE, "Physics Letters B", HIGGS_DOI))
        self.assertEqual(get.call_count, 1)

    def test_year_is_the_earliest_given(self):
        work = {"message": {**CROSSREF_WORK["message"], "issued": {"date-parts": [[2013]]}}}
        found, _ = self.look_up(reply(text=ARXIV_FEED), reply(json=work), arxiv_id="1207.7214")
        self.assertEqual(found.year, 2012)

    def test_markup_in_a_crossref_title_is_removed(self):
        work = {"message": {"title": ["Cas9 <i>in vivo</i> &amp; beyond"]}}
        found, _ = self.look_up(reply(json=work), doi="10.1/x")
        self.assertEqual(found.title, "Cas9 in vivo & beyond")

    def test_footnote_mark_on_a_crossref_title_is_removed(self):
        found, _ = self.look_up(reply(json={"message": {"title": ["Hybrid forecasting of geopolitical events†"]}}), doi="10.1/x")
        self.assertEqual(found.title, "Hybrid forecasting of geopolitical events")

    def test_unknown_identifiers_find_nothing(self):
        found, _ = self.look_up(reply(text=ARXIV_UNKNOWN), arxiv_id="9999.99999")
        self.assertIsNone(found)
        found, _ = self.look_up(reply(404), doi="10.1/missing")
        self.assertIsNone(found)

    def test_a_failed_service_is_skipped(self):
        found, _ = self.look_up(requests.Timeout("slow"), reply(json=CROSSREF_WORK), arxiv_id="1207.7214", doi=HIGGS_DOI)
        self.assertEqual(found.title, HIGGS_TITLE)

        found, _ = self.look_up(reply(text=ARXIV_FEED), reply(503), arxiv_id="1207.7214")
        self.assertEqual((found.title, found.venue), (HIGGS_TITLE, ""))

    def test_garbage_is_no_answer(self):
        found, _ = self.look_up(reply(text="<not xml"), arxiv_id="1207.7214")
        self.assertIsNone(found)
        found, _ = self.look_up(mock.Mock(status_code=200, json=mock.Mock(side_effect=ValueError)), doi="10.1/x")
        self.assertIsNone(found)

    def test_nothing_to_ask_with(self):
        with mock.patch("papers.metadata.requests.get") as get:
            self.assertIsNone(look_up(None, None))
        get.assert_not_called()


class MatchesPageTests(SimpleTestCase):
    PAGE = """arXiv:1207.7214v2 [hep-ex] 31 Aug 2012
EUROPEAN ORGANISATION FOR NUCLEAR RESEARCH (CERN)
Observation of a New Particle in the Search for the Standard
Model Higgs Boson with the ATLAS Detector at the LHC
The ATLAS Collaboration"""

    def test_title_printed_on_the_page(self):
        self.assertTrue(matches_page(HIGGS_TITLE, self.PAGE))

    def test_title_of_another_paper(self):
        self.assertFalse(matches_page("Attention is all you need", self.PAGE))

    def test_maths_written_differently_is_tolerated(self):
        title = "Observation of a new particle in the search for the Standard Model Higgs boson at $\\sqrt{s}$ = 7 TeV"
        page = self.PAGE.replace("at the LHC", "at the LHC at √s = 7 TeV")
        self.assertTrue(matches_page(title, page))

    def test_empty_title(self):
        self.assertFalse(matches_page("", self.PAGE))



def feed(*entries):
    """An arXiv API answer with entries given as (arxiv_id, title, doi)."""
    body = "".join(
        f"<entry><id>http://arxiv.org/abs/{arxiv_id}v1</id><title>{title}</title>"
        + (f"<arxiv:doi>{doi}</arxiv:doi>" if doi else "") + "</entry>"
        for arxiv_id, title, doi in entries
    )
    return reply(text=f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">{body}</feed>')


class FindArxivIdTests(SimpleTestCase):
    DOI = "10.1109/cvpr.2016.90"
    TITLE = "Deep Residual Learning for Image Recognition"

    def find(self, *replies, doi=DOI):
        with mock.patch("papers.metadata.requests.get", side_effect=replies) as get:
            return find_arxiv_id(doi), get

    def test_doi_issued_by_arxiv_needs_no_lookup(self):
        found, get = self.find(doi="10.48550/arxiv.1706.03762")
        self.assertEqual(found, "1706.03762")
        get.assert_not_called()

    def test_arxiv_record_carrying_the_doi(self):
        found, get = self.find(feed(("1602.03837", "Observation of Gravitational Waves", self.DOI)))
        self.assertEqual(found, "1602.03837")
        self.assertEqual(get.call_args.kwargs["params"]["search_query"], f"doi:{self.DOI}")
        self.assertEqual(get.call_count, 1)

    def test_title_from_crossref_searched_on_arxiv(self):
        found, get = self.find(
            feed(),  # no arXiv record carries the DOI
            reply(json={"message": {"title": [self.TITLE]}}),
            feed(("1512.99999", "Deep Residual Learning for Image Recognition Revisited", None),
                 ("1512.03385", "Deep Residual Learning for\n  Image Recognition", None)),
        )
        self.assertEqual(found, "1512.03385")
        self.assertEqual(get.call_args.kwargs["params"]["search_query"], 'ti:"deep residual learning for image recognition"')

    def test_same_title_with_another_doi_is_another_paper(self):
        found, _ = self.find(
            feed(),
            reply(json={"message": {"title": [self.TITLE]}}),
            feed(("1512.03385", self.TITLE, "10.1000/someone.else")),
        )
        self.assertIsNone(found)

    def test_short_titles_are_not_searched(self):
        found, get = self.find(feed(), reply(json={"message": {"title": ["Deep learning"]}}))
        self.assertIsNone(found)
        self.assertEqual(get.call_count, 2)

    def test_not_on_arxiv(self):
        found, _ = self.find(feed(), reply(json={"message": {"title": ["Highly accurate protein structure prediction with AlphaFold"]}}), feed())
        self.assertIsNone(found)
        found, _ = self.find(feed(), reply(404))
        self.assertIsNone(found)

    def test_unreachable_services_raise(self):
        with self.assertRaises(requests.ConnectionError):
            self.find(requests.ConnectionError("down"))
