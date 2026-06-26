from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import Department, Program
from apps.committees.models import Committee
from apps.people.models import PeopleProfile
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"
OTHER_HOST = "xyz.heiplatform.local"


class AcademicMasterApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.other_tenant = Tenant.objects.create(
            name="XYZ College",
            slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin@example.com", "TENANT_ADMIN")
        cls.officer = create_member(cls.tenant, "officer@example.com", "DISCLOSURE_OFFICER")
        cls.department = Department.objects.create(
            tenant=cls.tenant,
            name="Physics",
            slug="physics",
            code="PHY",
        )
        cls.other_department = Department.objects.create(
            tenant=cls.other_tenant,
            name="Commerce",
            slug="commerce",
            code="COM",
        )
        cls.program = Program.objects.create(
            tenant=cls.tenant,
            department=cls.department,
            name="B.Sc. Physics",
            code="BSC-PHY",
        )
        cls.other_program = Program.objects.create(
            tenant=cls.other_tenant,
            department=cls.other_department,
            name="B.Com.",
            code="BCOM",
        )
        cls.person = PeopleProfile.objects.create(
            tenant=cls.tenant,
            department=cls.department,
            full_name="Dr. A. Kumar",
            designation="Professor",
            profile_type=PeopleProfile.ProfileType.FACULTY,
        )
        cls.other_person = PeopleProfile.objects.create(
            tenant=cls.other_tenant,
            department=cls.other_department,
            full_name="Dr. B. Sharma",
            designation="Assistant Professor",
            profile_type=PeopleProfile.ProfileType.FACULTY,
        )
        cls.committee = Committee.objects.create(
            tenant=cls.tenant,
            code="IQAC",
            name="Internal Quality Assurance Cell",
            committee_type=Committee.CommitteeType.IQAC,
        )
        cls.other_committee = Committee.objects.create(
            tenant=cls.other_tenant,
            code="ICC",
            name="Internal Complaints Committee",
            committee_type=Committee.CommitteeType.ICC,
        )

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_admin_can_create_department_and_program(self):
        client = self._client(self.admin)
        department_response = client.post(
            "/api/v1/departments/",
            {
                "name": "Chemistry",
                "slug": "chemistry",
                "code": "CHEM",
                "description": "Department of Chemistry",
                "status": "active",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(department_response.status_code, 201)

        program_response = client.post(
            "/api/v1/programs/",
            {
                "department": department_response.data["id"],
                "name": "B.Sc. Chemistry",
                "code": "BSC-CHEM",
                "level": "ug",
                "duration_text": "3 Years",
                "mode": "regular",
                "status": "active",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(program_response.status_code, 201)
        self.assertEqual(program_response.data["department_name"], "Chemistry")

    def test_foreign_keys_cannot_cross_tenant_boundaries(self):
        client = self._client(self.admin)

        program_response = client.post(
            "/api/v1/programs/",
            {
                "department": str(self.other_department.id),
                "name": "Invalid Cross Tenant Program",
                "code": "BAD-PROG",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(program_response.status_code, 400)

        fee_response = client.post(
            "/api/v1/fee-structures/",
            {
                "program": str(self.other_program.id),
                "academic_year": "2026-27",
                "components": [{"head": "Tuition", "amount_inr": 1000}],
                "total_amount_inr": "1000.00",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(fee_response.status_code, 400)

        people_response = client.post(
            "/api/v1/people/",
            {
                "department": str(self.other_department.id),
                "full_name": "Invalid Person",
                "profile_type": "faculty",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(people_response.status_code, 400)

        member_response = client.post(
            "/api/v1/committee-members/",
            {
                "committee": str(self.committee.id),
                "person": str(self.other_person.id),
                "role_in_committee": "Member",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(member_response.status_code, 400)

        committee_member_response = client.post(
            "/api/v1/committee-members/",
            {
                "committee": str(self.other_committee.id),
                "person": str(self.person.id),
                "role_in_committee": "Member",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(committee_member_response.status_code, 400)

    def test_people_and_committee_member_responses_include_display_fields(self):
        client = self._client(self.admin)
        people_response = client.get("/api/v1/people/", HTTP_HOST=HOST)
        self.assertEqual(people_response.status_code, 200)
        self.assertEqual(people_response.data["results"][0]["department_name"], "Physics")

        member_response = client.post(
            "/api/v1/committee-members/",
            {
                "committee": str(self.committee.id),
                "person": str(self.person.id),
                "role_in_committee": "Coordinator",
                "sequence": 1,
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(member_response.status_code, 201)
        self.assertEqual(member_response.data["committee_name"], "Internal Quality Assurance Cell")
        self.assertEqual(member_response.data["person_name"], "Dr. A. Kumar")

    def test_officer_without_academic_permission_cannot_create_department(self):
        response = self._client(self.officer).post(
            "/api/v1/departments/",
            {"name": "Blocked", "slug": "blocked", "code": "BLK"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 403)

    def test_list_is_tenant_scoped(self):
        response = self._client(self.admin).get("/api/v1/departments/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        names = [row["name"] for row in response.data["results"]]
        self.assertIn("Physics", names)
        self.assertNotIn("Commerce", names)
