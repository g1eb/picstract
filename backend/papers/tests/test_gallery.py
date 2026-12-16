from datetime import timedelta

from django.core.cache import caches
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from papers.categories import Category, guess_category
from papers.models import Paper

LOCAL_CACHES = {name: {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"} for name in ("default", "views")}


def make_paper(title: str, days_old: int = 0, **fields) -> Paper:
    fields = {"visibility": Paper.Visibility.PUBLIC, "is_published": True, "doi": f"10.1000/{title}", **fields}
    paper = Paper.objects.create(title=title, **fields)
    Paper.objects.filter(pk=paper.pk).update(created_at=timezone.now() - timedelta(days=days_old))
    return paper


class GallerySearchTests(TestCase):
    url = reverse("paper-list")

    def titles(self, **params) -> list[str]:
        response = self.client.get(self.url, params)
        self.assertEqual(response.status_code, 200)
        return [paper["title"] for paper in response.json()["results"]]

    def test_search_looks_in_titles_authors_fields_and_summaries(self):
        make_paper("Attention Is All You Need", authors=[{"first": "Ashish", "last": "Vaswani"}])
        make_paper("Sleep and memory", field="Neuroscience", analysis={"one_liner": "Mice remember mazes"})
        make_paper("Black holes", field="Astrophysics")

        self.assertEqual(self.titles(q="attention"), ["Attention Is All You Need"])
        self.assertEqual(self.titles(q="vaswani"), ["Attention Is All You Need"])
        self.assertEqual(self.titles(q="neuroscience"), ["Sleep and memory"])
        self.assertEqual(self.titles(q="mazes"), ["Sleep and memory"])

    def test_words_match_from_their_start(self):
        make_paper("A programmable dual-RNA-guided endonuclease")
        make_paper("A journal of internal medicine")
        self.assertEqual(self.titles(q="rna"), ["A programmable dual-RNA-guided endonuclease"])
        self.assertEqual(self.titles(q="endonuc"), ["A programmable dual-RNA-guided endonuclease"])

    def test_odd_characters_are_searched_literally(self):
        make_paper("C++ (and friends) at 50% speed")
        self.assertEqual(self.titles(q="c++"), ["C++ (and friends) at 50% speed"])
        self.assertEqual(self.titles(q="(and"), ["C++ (and friends) at 50% speed"])
        self.assertEqual(self.titles(q="[unclosed"), [])

    def test_every_word_must_match(self):
        make_paper("Sleep and memory in mice")
        make_paper("Sleep in birds")
        self.assertEqual(self.titles(q="sleep mice"), ["Sleep and memory in mice"])

    def test_search_never_shows_papers_outside_the_gallery(self):
        make_paper("Secret sleep study", visibility=Paper.Visibility.UNLISTED, doi=None)
        self.assertEqual(self.titles(q="sleep"), [])

    def test_filter_by_category(self):
        make_paper("Cells", category=Category.BIOLOGY)
        make_paper("Stars", category=Category.PHYSICS)
        self.assertEqual(self.titles(category="biology"), ["Cells"])
        self.assertEqual(len(self.titles(category="not-a-category")), 2)

    def test_sorting(self):
        make_paper("old upload, new research", days_old=5, year=2024, view_count=1)
        make_paper("new upload, popular", days_old=0, year=2017, view_count=50)
        make_paper("middle, no year", days_old=2, view_count=7)

        self.assertEqual(self.titles(), ["new upload, popular", "middle, no year", "old upload, new research"])
        self.assertEqual(self.titles(sort="popular"),
                         ["new upload, popular", "middle, no year", "old upload, new research"])
        self.assertEqual(self.titles(sort="year"),
                         ["old upload, new research", "new upload, popular", "middle, no year"])

    def test_categories_list_only_those_with_gallery_papers(self):
        make_paper("a", category=Category.BIOLOGY)
        make_paper("b", category=Category.BIOLOGY)
        make_paper("c", category=Category.OTHER)
        make_paper("d", category=Category.PHYSICS)
        make_paper("hidden", category=Category.CHEMISTRY, is_published=False)

        response = self.client.get(reverse("paper-categories"))

        self.assertEqual([(row["value"], row["count"]) for row in response.json()],
                         [("biology", 2), ("physics", 1), ("other", 1)])
        self.assertEqual(response.json()[0]["label"], "Biology")

    def test_guess_category_from_field(self):
        self.assertEqual(guess_category("Machine learning"), "computer_science")
        self.assertEqual(guess_category("Astrophysics"), "physics")
        self.assertEqual(guess_category("Structural biology"), "biology")
        self.assertEqual(guess_category("Cognitive neuroscience"), "mind")
        self.assertEqual(guess_category("Forecasting and decision science"), "social_sciences")
        self.assertEqual(guess_category("Basket weaving"), "other")


@override_settings(CACHES=LOCAL_CACHES)
class ViewCountTests(TestCase):
    def setUp(self):
        caches["views"].clear()

    def view(self, paper, ip="203.0.113.1"):
        response = self.client.get(reverse("paper-detail", args=[paper.slug]), REMOTE_ADDR=ip)
        self.assertEqual(response.status_code, 200)
        paper.refresh_from_db()
        return paper.view_count

    def test_each_visitor_counts_once_a_day(self):
        paper = make_paper("Popular")
        self.assertEqual(self.view(paper), 1)
        self.assertEqual(self.view(paper), 1)
        self.assertEqual(self.view(paper, ip="203.0.113.2"), 2)

    def test_a_cache_outage_does_not_break_the_page(self):
        paper = make_paper("Popular")
        broken = {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": "redis://127.0.0.1:1/0"}
        with self.settings(CACHES={**LOCAL_CACHES, "views": broken}):
            self.assertEqual(self.view(paper), 0)
