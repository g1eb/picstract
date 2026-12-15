from django.test import SimpleTestCase

from papers.tei import parse_tei
from papers.verify import VerificationFailed, normalize, verify

from .analysis_factory import QUOTE, make_analysis, panel
from .tei_factory import make_tei


def extracted(**tei_kwargs) -> dict:
    data = parse_tei(make_tei(**tei_kwargs)).to_dict()
    data["sections"][2]["paragraphs"].append(
        "Rested mice recalled 87.5% of arms versus 61% after deprivation (n = 40)."
    )
    return data


class NormalizeTests(SimpleTestCase):
    def test_private_use_characters(self):
        self.assertEqual(normalize("ratio \uf08910:1"), "ratio 10:1")

    def test_typography_and_spacing(self):
        self.assertEqual(normalize("“Cas9”  cleaves – DNA ( fast ) ."), '"cas9" cleaves - dna (fast).')


class VerifyTests(SimpleTestCase):
    def test_faithful_analysis_passes_unchanged(self):
        data, report = verify(make_analysis(), extracted())
        self.assertEqual(data["why"]["evidence"][0]["quote"], QUOTE)
        self.assertEqual(report.dropped_evidence, [])

    def test_quotes_match_despite_typography(self):
        quote = "“Sleep deprivation reduced recall in the maze task compared with rested controls”"
        data, _ = verify(make_analysis(why=panel(quote=quote)), extracted())
        self.assertEqual(len(data["why"]["evidence"]), 1)

    def test_invented_quote_is_dropped(self):
        why = panel()
        why["evidence"].append({"quote": "Sleep doubled the size of the hippocampus in every mouse.", "section": "x"})
        data, report = verify(make_analysis(why=why), extracted())
        self.assertEqual(len(data["why"]["evidence"]), 1)
        self.assertEqual(report.dropped_evidence, ["Sleep doubled the size of the hippocampus in every mouse."])

    def test_panel_without_any_real_evidence_fails(self):
        with self.assertRaisesRegex(VerificationFailed, "how panel"):
            verify(make_analysis(how=panel(quote="Mice that nap become geniuses within a week.")), extracted())

    def test_number_in_caption_must_be_in_paper(self):
        ok = panel(caption="Rested mice recalled 87.5% of the maze.")
        verify(make_analysis(what=ok), extracted())

        invented = panel(caption="Rested mice recalled 95% of the maze.")
        with self.assertRaisesRegex(VerificationFailed, "what caption"):
            verify(make_analysis(what=invented), extracted())

    def test_key_point_with_invented_number_is_dropped(self):
        what = panel(key_points=["40 mice took part", "Recall improved by 300%"])
        data, report = verify(make_analysis(what=what), extracted())
        self.assertEqual(data["what"]["key_points"], ["40 mice took part"])
        self.assertEqual(report.dropped_key_points, ["Recall improved by 300%"])

    def test_numbers_need_their_value_inside_a_real_quote(self):
        good = {"value": "87.5", "unit": "%", "label": "Arms recalled after sleep",
                "quote": "Rested mice recalled 87.5% of arms versus 61% after deprivation"}
        wrong_value = {**good, "value": "91.2"}
        fake_quote = {**good, "quote": "Rested mice recalled 87.5% of every maze ever built"}

        data, report = verify(make_analysis(numbers=[good, wrong_value, fake_quote]), extracted())

        self.assertEqual([n["value"] for n in data["numbers"]], ["87.5"])
        self.assertEqual(report.dropped_numbers, ["91.2", "87.5"])

    def test_too_short_quotes_do_not_count(self):
        with self.assertRaises(VerificationFailed):
            verify(make_analysis(why=panel(quote="the maze")), extracted())
