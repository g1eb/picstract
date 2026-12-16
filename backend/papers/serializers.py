from rest_framework import serializers

from .models import Job, Panel, Paper


class JobSerializer(serializers.ModelSerializer):
    paper_slug = serializers.SlugRelatedField(source="paper", slug_field="slug", read_only=True)
    paper_title = serializers.CharField(source="paper.title", read_only=True, default=None)

    class Meta:
        model = Job
        fields = ["id", "status", "paper_slug", "paper_title", "error_code", "error_message", "created_at"]
        read_only_fields = fields


class PanelSerializer(serializers.ModelSerializer):
    # Site-relative ("/media/panels/..."), so it works behind the Vite proxy and any CDN in front.
    image = serializers.SerializerMethodField()

    def get_image(self, panel: Panel) -> str | None:
        return panel.image.url if panel.image else None

    class Meta:
        model = Panel
        fields = ["kind", "order", "headline", "caption", "image", "alt_text"]


class PaperListSerializer(serializers.ModelSerializer):
    one_liner = serializers.SerializerMethodField()
    panels = PanelSerializer(many=True, read_only=True)

    class Meta:
        model = Paper
        fields = ["slug", "title", "authors", "year", "venue", "field", "category", "one_liner", "panels", "created_at"]

    def get_one_liner(self, paper) -> str:
        return (paper.analysis or {}).get("one_liner", "")


class PaperDetailSerializer(serializers.ModelSerializer):
    panels = PanelSerializer(many=True, read_only=True)
    doi_url = serializers.SerializerMethodField()
    arxiv_url = serializers.SerializerMethodField()

    class Meta:
        model = Paper
        fields = [
            "slug", "title", "authors", "year", "venue", "field", "abstract", "doi", "doi_url",
            "arxiv_id", "arxiv_url", "bibtex", "visibility", "analysis", "panels", "created_at",
        ]

    def get_doi_url(self, paper):
        return f"https://doi.org/{paper.doi}" if paper.doi else None

    def get_arxiv_url(self, paper):
        return f"https://arxiv.org/abs/{paper.arxiv_id}" if paper.arxiv_id else None
