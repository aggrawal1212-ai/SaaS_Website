"""Default SaaS subscription catalog and plan-limit definitions.

This is deliberately payment-gateway agnostic. P10 Part 1 is manual-first:
platform staff may assign plans, record invoices, and review soft limit usage
without charging a card or deleting tenant content.
"""

PLAN_LIMIT_DEFINITIONS = [
    {
        "key": "public_pages",
        "label": "Public pages",
        "unit": "count",
        "description": "Total public website pages, including draft and published pages.",
        "enforcement": "soft",
    },
    {
        "key": "public_documents",
        "label": "Public documents",
        "unit": "count",
        "description": "Publicly visible document/file records.",
        "enforcement": "soft",
    },
    {
        "key": "storage_bytes",
        "label": "Storage",
        "unit": "bytes",
        "description": "Total tenant-owned media/file metadata size.",
        "enforcement": "soft",
    },
    {
        "key": "admin_users",
        "label": "Tenant admins",
        "unit": "count",
        "description": "Active users holding the tenant admin role.",
        "enforcement": "soft",
    },
    {
        "key": "sub_admin_users",
        "label": "Sub-admin/staff users",
        "unit": "count",
        "description": "Active non-primary tenant staff memberships.",
        "enforcement": "soft",
    },
    {
        "key": "custom_domains",
        "label": "Custom domains",
        "unit": "count",
        "description": "Custom domain records excluding the default platform subdomain.",
        "enforcement": "soft",
    },
    {
        "key": "enabled_modules",
        "label": "Enabled modules",
        "unit": "count",
        "description": "Optional modules enabled for the institution.",
        "enforcement": "soft",
    },
]

DEFAULT_SUBSCRIPTION_PLANS = [
    {
        "code": "starter",
        "name": "Starter",
        "description": "Small college website with core public content and manual support.",
        "tier_order": 10,
        "monthly_price_paise": 0,
        "annual_price_paise": 0,
        "support_level": "standard",
        "features": {
            "custom_domain": False,
            "advanced_support": False,
            "compliance_pack": True,
            "public_analytics": True,
        },
        "limits": {
            "public_pages": 50,
            "public_documents": 500,
            "storage_bytes": 5 * 1024 * 1024 * 1024,
            "admin_users": 3,
            "sub_admin_users": 15,
            "custom_domains": 0,
            "enabled_modules": 8,
        },
    },
    {
        "code": "professional",
        "name": "Professional",
        "description": "University or large college website with custom domain and higher operational limits.",
        "tier_order": 20,
        "monthly_price_paise": 0,
        "annual_price_paise": 0,
        "support_level": "priority",
        "features": {
            "custom_domain": True,
            "advanced_support": True,
            "compliance_pack": True,
            "public_analytics": True,
        },
        "limits": {
            "public_pages": 500,
            "public_documents": 5000,
            "storage_bytes": 50 * 1024 * 1024 * 1024,
            "admin_users": 10,
            "sub_admin_users": 100,
            "custom_domains": 3,
            "enabled_modules": 20,
        },
    },
    {
        "code": "enterprise",
        "name": "Enterprise",
        "description": "Custom institutional deployment with negotiated support, compliance, and storage limits.",
        "tier_order": 30,
        "monthly_price_paise": 0,
        "annual_price_paise": 0,
        "support_level": "dedicated",
        "features": {
            "custom_domain": True,
            "advanced_support": True,
            "compliance_pack": True,
            "public_analytics": True,
            "custom_limits": True,
        },
        "limits": {
            "public_pages": None,
            "public_documents": None,
            "storage_bytes": None,
            "admin_users": None,
            "sub_admin_users": None,
            "custom_domains": None,
            "enabled_modules": None,
        },
    },
]
