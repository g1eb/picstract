from django.test import TestCase
from django.urls import reverse

from papers.models import Panel, Paper


def make_paper(**kwargs) -> Paper:
    defaults = {"title": "Sleep and memory", "is_published": True, "visibility": Paper.Visibility.PUBLIC}
    return Paper.objects.create(**{**defaults, **kwargs})


class PaperModelTests(TestCase):
    def test_slug_has_title_and_random_token(self):
        a = make_paper(title="Attention Is All You Need")
        b = make_paper(title="Attention Is All You Need")
        self.assertTrue(a.slug.startswith("attention-is-all-you-need-"))
        self.assertNotEqual(a.slug, b.slug)


class PaperListTests(TestCase):
    def test_gallery_lists_only_public_published_papers(self):
        public = make_paper(title="Public", doi="10.1000/abc")
        make_paper(title="Unlisted", visibility=Paper.Visibility.UNLISTED)
        make_paper(title="Unfinished", is_published=False)

        response = self.client.get(reverse("paper-list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual([p["slug"] for p in response.json()["results"]], [public.slug])

    def test_gallery_cards_have_summary_and_panel_images(self):
        paper = make_paper(doi="10.1000/abc", analysis={"one_liner": "Sleep helps mice remember."})
        Panel.objects.create(paper=paper, kind="why", order=1, headline="h", caption="c", image="panels/1-why-a.webp")

        card = self.client.get(reverse("paper-list")).json()["results"][0]

        self.assertEqual(card["one_liner"], "Sleep helps mice remember.")
        self.assertEqual(card["panels"][0]["image"], "/media/panels/1-why-a.webp")


class PaperDetailTests(TestCase):
    def test_detail_includes_panels_and_links(self):
        paper = make_paper(doi="10.1000/abc", arxiv_id="1706.03762")
        Panel.objects.create(paper=paper, kind="how", order=2, headline="Mazes", caption="They trained mice.",
                             image="panels/7-how-abc.webp")
        Panel.objects.create(paper=paper, kind="why", order=1, headline="Memory", caption="Why sleep?")

        data = self.client.get(reverse("paper-detail", args=[paper.slug])).json()

        self.assertEqual([p["kind"] for p in data["panels"]], ["why", "how"])
        self.assertEqual([p["image"] for p in data["panels"]], [None, "/media/panels/7-how-abc.webp"])
        self.assertEqual(data["doi_url"], "https://doi.org/10.1000/abc")
        self.assertEqual(data["arxiv_url"], "https://arxiv.org/abs/1706.03762")

    def test_unlisted_paper_is_reachable_by_slug(self):
        paper = make_paper(visibility=Paper.Visibility.UNLISTED)
        response = self.client.get(reverse("paper-detail", args=[paper.slug]))
        self.assertEqual(response.status_code, 200)

    def test_unfinished_paper_is_hidden(self):
        paper = make_paper(is_published=False)
        response = self.client.get(reverse("paper-detail", args=[paper.slug]))
        self.assertEqual(response.status_code, 404)
