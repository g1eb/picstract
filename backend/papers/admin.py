from django.contrib import admin

from .models import DocumentHash, Job, Panel, Paper


class PanelInline(admin.TabularInline):
    model = Panel
    extra = 0


@admin.register(Paper)
class PaperAdmin(admin.ModelAdmin):
    list_display = ["title", "year", "doi", "arxiv_id", "visibility", "is_published", "created_at"]
    list_filter = ["visibility", "is_published"]
    search_fields = ["title", "doi", "arxiv_id", "slug"]
    readonly_fields = ["slug", "created_at", "updated_at"]
    inlines = [PanelInline]


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ["id", "status", "original_filename", "page_count", "cost_usd", "created_at"]
    list_filter = ["status", "error_code"]
    search_fields = ["id", "sha256", "original_filename"]
    readonly_fields = ["id", "sha256", "client_hash", "created_at", "updated_at", "finished_at"]


@admin.register(DocumentHash)
class DocumentHashAdmin(admin.ModelAdmin):
    list_display = ["sha256", "paper", "created_at"]
    search_fields = ["sha256"]
