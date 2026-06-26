from rest_framework import serializers

from apps.tenants.middleware import get_current_tenant

from .models import Committee, CommitteeMember


def _request_tenant(serializer):
    request = serializer.context.get("request")
    return get_current_tenant(request) if request is not None else None


class CommitteeMemberSerializer(serializers.ModelSerializer):
    committee_name = serializers.CharField(source="committee.name", read_only=True)
    person_name = serializers.CharField(source="person.full_name", read_only=True)
    person_designation = serializers.CharField(source="person.designation", read_only=True)

    class Meta:
        model = CommitteeMember
        fields = [
            "id", "committee", "committee_name", "person", "person_name", "person_designation",
            "role_in_committee", "sequence", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "committee_name", "person_name", "person_designation", "created_at", "updated_at"]

    def validate_committee(self, committee):
        tenant = _request_tenant(self)
        if tenant is not None and committee.tenant_id != tenant.id:
            raise serializers.ValidationError("Selected committee does not belong to the current tenant.")
        return committee

    def validate_person(self, person):
        tenant = _request_tenant(self)
        if tenant is not None and person.tenant_id != tenant.id:
            raise serializers.ValidationError("Selected person does not belong to the current tenant.")
        return person


class CommitteeSerializer(serializers.ModelSerializer):
    members = CommitteeMemberSerializer(many=True, read_only=True)
    member_count = serializers.IntegerField(source="members.count", read_only=True)

    class Meta:
        model = Committee
        fields = [
            "id", "code", "name", "description", "committee_type", "status", "members",
            "member_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "members", "member_count", "created_at", "updated_at"]
