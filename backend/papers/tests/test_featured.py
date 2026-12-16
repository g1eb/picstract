from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from papers.models import Paper


def make_paper(title: str, days_old: int, **fields) -> Paper:
    fields = {"visibility": Paper.Visibility.PUBLIC, "is_published": True, "doi": f"10.1000/{title}", **fields}
    paper = Paper.objects.create(title=title, **fields)
    Paper.objects.filter(pk=paper.pk).update(created_at=timezone.now() - timedelta(days=days_old))
    return paper


class FeaturedPapersTests(TestCase):
    url = reverse("paper-featured")

    def titles(self) -> list[str]:
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        return [paper["title"] for paper in response.json()]

    def test_without_picks_the_newest_three_are_shown(self):
        for days in range(5):
            make_paper(f"p{days}", days)
        self.assertEqual(self.titles(), ["p0", "p1", "p2"])

    def test_picked_papers_come_first_and_the_newest_fill_the_rest(self):
        for days in range(5):
            make_paper(f"p{days}", days)
        Paper.objects.filter(title__in=["p4", "p3"]).update(featured=True)
        self.assertEqual(self.titles(), ["p3", "p4", "p0"])

    def test_at_most_three_picks_are_shown(self):
        for days in range(5):
            make_paper(f"p{days}", days, featured=True)
        self.assertEqual(self.titles(), ["p0", "p1", "p2"])

    def test_only_gallery_papers_are_shown_even_if_picked(self):
        make_paper("listed", 3)
        make_paper("unlisted", 0, featured=True, visibility=Paper.Visibility.UNLISTED, doi="")
        make_paper("unfinished", 0, featured=True, is_published=False)
        self.assertEqual(self.titles(), ["listed"])

    def test_removing_a_paper_unfeatures_it(self):
        paper = make_paper("gone", 0, featured=True)
        paper.remove()
        paper.refresh_from_db()
        self.assertFalse(paper.featured)

    def test_admin_can_tick_featured_in_the_list(self):
        paper = make_paper("pick me", 0)
        self.client.force_login(User.objects.create_superuser("admin", "a@example.com", "pw"))
        response = self.client.post(reverse("admin:papers_paper_changelist"), {
            "form-TOTAL_FORMS": "1", "form-INITIAL_FORMS": "1",
            "form-0-id": str(paper.pk), "form-0-featured": "on", "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        paper.refresh_from_db()
        self.assertTrue(paper.featured)
