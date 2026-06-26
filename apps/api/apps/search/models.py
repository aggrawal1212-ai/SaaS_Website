from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class SearchIndexEntry(BaseModel):
    """Tenant-scoped search index (project plan section 20.10).

    Only records with is_public=True are exposed by the public search API.
    A PostgreSQL tsvector column and GIN index are added in the hardening
    phase; the initial implementation uses simple text matching so it runs
    on every backend.
    """

    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.CASCADE, related_name="search_entries"
    )
    source_type = models.CharField(max_length=64)
    source_id = models.UUIDField()
    title = models.CharField(max_length=255, blank=True)
    body_text = models.TextField(blank=True)
    public_url = models.CharField(max_length=512, blank=True)
    is_public = models.BooleanField(default=True)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "source_type", "source_id"], name="uniq_search_source"
            ),
        ]

    def __str__(self):
        return f"{self.source_type}:{self.source_id}"
