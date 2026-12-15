from django.test import SimpleTestCase

from papers.bibtex import citation_key, make_bibtex

AUTHORS = [{"first": "Ashish", "last": "Vaswani"}, {"first": "Noam", "last": "Shazeer"}]


class BibtexTests(SimpleTestCase):
    def test_journal_article(self):
        entry = make_bibtex(
            title="Attention Is All You Need", authors=AUTHORS, year=2017,
            venue="Advances in Neural Information Processing Systems", doi="10.5555/3295222.3295349",
        )
        self.assertEqual(entry, (
            "@article{vaswani2017attention,\n"
            "  title = {{Attention Is All You Need}},\n"
            "  author = {Vaswani, Ashish and Shazeer, Noam},\n"
            "  year = {2017},\n"
            "  journal = {Advances in Neural Information Processing Systems},\n"
            "  doi = {10.5555/3295222.3295349}\n"
            "}"
        ))

    def test_arxiv_preprint(self):
        entry = make_bibtex(title="Attention Is All You Need", authors=AUTHORS, year=2017, arxiv_id="1706.03762")
        self.assertTrue(entry.startswith("@misc{vaswani2017attention,"))
        self.assertIn("eprint = {1706.03762}", entry)
        self.assertIn("archivePrefix = {arXiv}", entry)
        self.assertIn("url = {https://arxiv.org/abs/1706.03762}", entry)

    def test_escapes_latex_specials(self):
        entry = make_bibtex(title="R&D at 50% cost", authors=[], venue="J. of A_B")
        self.assertIn("title = {{R\\&D at 50\\% cost}}", entry)
        self.assertIn("journal = {J. of A\\_B}", entry)

    def test_citation_key_handles_accents_and_stopwords(self):
        self.assertEqual(citation_key([{"first": "É", "last": "Gödel"}], 1931, "On Formally Undecidable"), "godel1931formally")
        self.assertEqual(citation_key([], None, "The"), "anonpaper")
