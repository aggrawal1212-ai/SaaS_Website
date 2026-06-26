"""Module catalog (project plan sections 7.1 and 7.3)."""

# (code, name, category, is_core)
MODULES = [
    # Mandatory core modules - cannot be disabled per tenant
    ("TENANT_MANAGEMENT", "Tenant Management", "core", True),
    ("WHITE_LABEL_THEME", "White-Label Theme", "core", True),
    ("PUBLIC_WEBSITE", "Public Website", "core", True),
    ("WEBSITE_BUILDER", "Website Builder", "core", True),
    ("UGC_DISCLOSURE", "UGC Self-Disclosure", "compliance", True),
    ("PUBLIC_SEARCH", "Public Search", "core", True),
    ("USER_ROLE_MANAGEMENT", "User & Role Management", "core", True),
    ("DOCUMENT_MANAGEMENT", "Document Management", "core", True),
    ("AUDIT_TRAIL", "Audit Trail", "core", True),
    ("WORKFLOW_APPROVAL", "Workflow/Approval", "core", True),
    ("NOTIFICATIONS", "Notifications", "communication", True),
    ("BACKUP_EXPORT", "Backup/Export Readiness", "core", True),
    # Optional modules - enabled per tenant
    ("ADMISSIONS", "Admissions", "admissions", False),
    ("PAYMENTS", "Payments", "payments", False),
    ("EXAM_MANAGEMENT", "Exam Management", "erp", False),
    ("STUDENT_ERP", "Student ERP", "erp", False),
    ("FACULTY_ERP", "Faculty ERP", "erp", False),
    ("ATTENDANCE", "Attendance", "erp", False),
    ("LMS", "LMS", "academic", False),
    ("HOSTEL", "Hostel", "erp", False),
    ("LIBRARY", "Library", "academic", False),
    ("PLACEMENT", "Placement", "other", False),
    ("ALUMNI_PORTAL", "Alumni Portal", "other", False),
    ("GRIEVANCE", "Grievance", "other", False),
    ("ACCREDITATION", "Accreditation", "compliance", False),
    ("INVENTORY_ASSETS", "Inventory/Assets", "erp", False),
    ("COMMUNICATION_GATEWAY", "Communication Gateway", "communication", False),
]
