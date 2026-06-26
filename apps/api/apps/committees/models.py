from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class Committee(BaseModel):
    """Governance bodies, ICC, SGRC, anti-ragging, IQAC, etc.

    A single committee record is reused wherever the UGC matrix references
    it (e.g. ICC appears under Administration and Student Life)."""

    class CommitteeType(models.TextChoices):
        GOVERNANCE = "governance"
        STATUTORY = "statutory"
        GRIEVANCE = "grievance"
        ANTI_RAGGING = "anti_ragging"
        ICC = "icc"
        IQAC = "iqac"
        FINANCE = "finance"
        ACADEMIC = "academic"
        OTHER = "other"

    class Status(models.TextChoices):
        ACTIVE = "active"
        INACTIVE = "inactive"
        ARCHIVED = "archived"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="committees")
    code = models.CharField(max_length=64)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    committee_type = models.CharField(max_length=16, choices=CommitteeType.choices, default=CommitteeType.OTHER)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "code"], name="uniq_committee_tenant_code")]

    def __str__(self):
        return self.name


class CommitteeMember(BaseModel):
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="committee_members")
    committee = models.ForeignKey(Committee, on_delete=models.CASCADE, related_name="members")
    person = models.ForeignKey("people.PeopleProfile", on_delete=models.CASCADE, related_name="committee_memberships")
    role_in_committee = models.CharField(max_length=255, blank=True)
    sequence = models.PositiveIntegerField(default=0)

    objects = TenantOwnedQuerySet.as_manager()

    class Meta:
        ordering = ["sequence"]
