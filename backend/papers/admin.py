from django.contrib import admin, messages
from django.template.response import TemplateResponse

from .budget import ESTIMATED_JOB_COST_USD
from .pipeline import start_redraw

from .models import DocumentHash, Job, Panel, Paper


class PanelInline(admin.TabularInline):
    model = Panel
    extra = 0


@admin.register(Paper)
class PaperAdmin(admin.ModelAdmin):
    list_display = ["title", "year", "doi", "arxiv_id", "category", "visibility", "is_published", "featured",
                    "view_count", "removed_at", "created_at"]
    list_editable = ["featured"]  # tick the boxes in the list, then Save
    list_filter = ["featured", "category", "visibility", "is_published", ("removed_at", admin.EmptyFieldListFilter)]
    search_fields = ["title", "doi", "arxiv_id", "slug"]
    readonly_fields = ["slug", "view_count", "removed_at", "created_at", "updated_at"]
    inlines = [PanelInline]
    actions = ["redraw_papers", "remove_papers", "allow_papers_again"]

    @admin.action(description="Redraw the panels (with optional feedback)…")
    def redraw_papers(self, request, queryset):
        if "apply" not in request.POST:
            return TemplateResponse(request, "admin/papers/paper/redraw.html", {
                **self.admin_site.each_context(request),
                "title": "Redraw the panels",
                "opts": self.model._meta,
                "papers": queryset,
                "minutes": "3 to 5",
                "estimate": f"{ESTIMATED_JOB_COST_USD * queryset.count():.2f}",
            })
        notes = request.POST.get("notes", "")
        for paper in queryset:
            try:
                start_redraw(paper, notes)
            except ValueError as exc:
                self.message_user(request, f"Not redrawn: {paper.title[:60]}: {exc}.", messages.WARNING)
            else:
                self.message_user(request, f"Redrawing: {paper.title[:60]}. Follow it under Jobs; the new "
                                           "drawings appear on the site when it's done.", messages.SUCCESS)
        return None

    @admin.action(description="Remove from Picstract (hide, delete the drawings, refuse new uploads of it)")
    def remove_papers(self, request, queryset):
        for paper in queryset:
            paper.remove()
        self.message_user(request, f"Removed {queryset.count()} paper(s). Their drawings are deleted and any "
                                   "new upload of them will be refused.", messages.SUCCESS)

    @admin.action(description="Allow again (undo Remove: the next upload of it draws it anew)")
    def allow_papers_again(self, request, queryset):
        count = queryset.filter(removed_at__isnull=False).count()
        for paper in queryset.filter(removed_at__isnull=False):
            paper.allow_again()
        self.message_user(request, f"Allowed {count} paper(s) again. They stay offline until someone uploads "
                                   "them, which draws them again.", messages.SUCCESS)

    def has_delete_permission(self, request, obj=None):
        # Deleting would forget the paper, so a new copy would be drawn and published again.
        # "Remove from Picstract" takes it down and keeps it blocked.
        return False


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ["id", "status", "paper", "redraw", "original_filename", "cost_usd", "created_at"]
    list_filter = ["status", "redraw", "error_code"]
    search_fields = ["id", "sha256", "original_filename"]
    readonly_fields = ["id", "sha256", "client_hash", "created_at", "updated_at", "finished_at"]


@admin.register(DocumentHash)
class DocumentHashAdmin(admin.ModelAdmin):
    list_display = ["sha256", "paper", "created_at"]
    search_fields = ["sha256"]
