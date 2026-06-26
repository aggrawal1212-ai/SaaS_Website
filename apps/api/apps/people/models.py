from django.db import models

from apps.core.models import BaseModel, TenantOwnedQuerySet


class PeopleProfile(BaseModel):
    """Administration, faculty, staff, and committee member profiles
    (project plan section 20.8). Reused across UGC disclosures,
    departments, and committees to avoid duplicate data."""

    class ProfileType(models.TextChoices):
        ADMINISTRATION = "administration"
        FACULTY = "faculty"
        STAFF = "staff"
        COMMITTEE_MEMBER = "committee_member"
        OFFICER = "officer"
        OTHER = "other"

    class Status(models.TextChoices):
        ACTIVE = "active"
        INACTIVE = "inactive"
        ARCHIVED = "archived"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="people_profiles")
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="people_profiles")
    department = models.ForeignKey("academics.Department", null=True, blank=True, on_delete=models.SET_NULL, related_name="people_profiles")
    full_name = models.CharField(max_length=255)
    photo_file = models.ForeignKey("documents.FileAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=64, blank=True)
    designation = models.CharField(max_length=255, blank=True)
    teaching_years = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    employee_code = models.CharField(max_length=64, blank=True)
    bio = models.TextField(blank=True)
    extra_data = models.JSONField(default=dict, blank=True)
    profile_type = models.CharField(max_length=24, choices=ProfileType.choices, default=ProfileType.STAFF)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)

    objects = TenantOwnedQuerySet.as_manager()

    def __str__(self):
        return self.full_name
