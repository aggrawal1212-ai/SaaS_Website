from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import Program
from apps.exams.models import ExamCandidate, ExamCentre, ExamRoom, ExamSession, ExamTimetableEntry, InvigilationAssignment, SeatAssignment
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"
OTHER_HOST = "xyz.heiplatform.local"


class ExamManagementApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University", slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY, status=Tenant.Status.ACTIVE,
        )
        cls.other_tenant = Tenant.objects.create(
            name="XYZ College", slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE, status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "exam-admin@example.com", "TENANT_ADMIN")
        cls.program = Program.objects.create(tenant=cls.tenant, name="B.Sc. Physics", code="BSC-PHY")
        cls.other_program = Program.objects.create(tenant=cls.other_tenant, name="B.Com.", code="BCOM")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def _enable(self, client, module_code="EXAM_MANAGEMENT"):
        response = client.patch(
            f"/api/v1/tenant-modules/{module_code}/", {"is_enabled": True}, HTTP_HOST=HOST
        )
        self.assertEqual(response.status_code, 200)

    def test_exam_endpoints_are_gated_by_module_flag(self):
        client = self._client()
        response = client.get("/api/v1/exams/sessions/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 403)

        self._enable(client)
        response = client.get("/api/v1/exams/sessions/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)

    def test_exam_operational_flow_and_summary(self):
        client = self._client()
        self._enable(client)

        response = client.post(
            "/api/v1/exams/sessions/",
            {
                "name": "June 2026 Semester Exam",
                "academic_year": "2025-26",
                "exam_type": "semester",
                "status": "scheduled",
                "start_date": "2026-06-20",
                "end_date": "2026-06-30",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)
        session_id = response.data["id"]

        response = client.post(
            "/api/v1/exams/centres/",
            {"code": "C001", "name": "Main Centre", "address": "Campus", "is_active": True},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)
        centre_id = response.data["id"]

        response = client.post(
            "/api/v1/exams/rooms/",
            {"centre": centre_id, "room_number": "101", "building": "Main", "floor": "Ground", "capacity": 30},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)
        room_id = response.data["id"]

        response = client.post(
            "/api/v1/exams/timetable/",
            {
                "session": session_id,
                "program": str(self.program.id),
                "course_code": "BSC-PHY-S2",
                "course_title": "B.Sc. Physics Semester II",
                "paper_code": "PHY-201",
                "paper_title": "Mechanics",
                "paper_type": "theory",
                "exam_date": "2026-06-20",
                "start_time": "10:00:00",
                "end_time": "13:00:00",
                "max_marks": 80,
                "min_marks": 27,
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)
        entry_id = response.data["id"]

        response = client.post(
            "/api/v1/exams/candidates/",
            {
                "session": session_id,
                "program": str(self.program.id),
                "roll_number": "ABC2026001",
                "enrollment_number": "ENR-001",
                "full_name": "Student One",
                "status": "regular",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)
        candidate_id = response.data["id"]

        response = client.post(
            "/api/v1/exams/seats/",
            {
                "timetable_entry": entry_id,
                "room": room_id,
                "candidate": candidate_id,
                "seat_label": "A-1",
                "row_number": 1,
                "column_number": 1,
                "sequence": 1,
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)

        response = client.post(
            "/api/v1/exams/invigilation/",
            {
                "timetable_entry": entry_id,
                "room": room_id,
                "staff_name": "Dr. Invigilator",
                "designation": "Assistant Professor",
                "role": "invigilator",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)

        response = client.get("/api/v1/exams/summary/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["readiness_percentage"], 100)
        self.assertEqual(response.data["counts"]["sessions"], 1)
        self.assertEqual(response.data["counts"]["timetable_entries"], 1)
        self.assertEqual(response.data["counts"]["candidates"], 1)
        self.assertEqual(response.data["counts"]["seat_assignments"], 1)
        self.assertEqual(response.data["counts"]["invigilation_assignments"], 1)

    def test_cross_tenant_program_is_rejected(self):
        client = self._client()
        self._enable(client)
        session = ExamSession.objects.create(
            tenant=self.tenant, name="June Exam", academic_year="2025-26", status=ExamSession.Status.SCHEDULED
        )

        response = client.post(
            "/api/v1/exams/candidates/",
            {
                "session": str(session.id),
                "program": str(self.other_program.id),
                "roll_number": "ABC2026002",
                "full_name": "Cross Tenant Student",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("program", response.data)

    def test_tenant_scoping_hides_other_tenant_exam_data(self):
        client = self._client()
        self._enable(client)
        ExamSession.objects.create(tenant=self.tenant, name="ABC Exam", academic_year="2025-26")
        ExamSession.objects.create(tenant=self.other_tenant, name="XYZ Exam", academic_year="2025-26")

        response = client.get("/api/v1/exams/sessions/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        names = [row["name"] for row in response.data["results"]]
        self.assertEqual(names, ["ABC Exam"])
