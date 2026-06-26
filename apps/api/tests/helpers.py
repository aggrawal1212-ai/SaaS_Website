from apps.accounts.models import TenantUserMembership, User
from apps.rbac.models import MembershipRole, Role


def create_member(tenant, email, role_code):
    """Create a user with an active membership and a system role in a tenant."""
    user = User.objects.create_user(email=email, password="test-pass-12345", full_name=email)
    membership = TenantUserMembership.objects.create(
        tenant=tenant,
        user=user,
        status=TenantUserMembership.Status.ACTIVE,
        membership_type=TenantUserMembership.MembershipType.STAFF,
    )
    role = Role.objects.get(code=role_code, tenant__isnull=True)
    MembershipRole.objects.create(membership=membership, role=role)
    return user
