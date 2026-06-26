from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.tenants.urls")),
    path("api/v1/", include("apps.rbac.urls")),
    path("api/v1/", include("apps.modules.urls")),
    path("api/v1/", include("apps.disclosures.urls")),
    path("api/v1/", include("apps.search.urls")),
    path("api/v1/", include("apps.documents.urls")),
    path("api/v1/", include("apps.audit.urls")),
    path("api/v1/", include("apps.notifications.urls")),
    path("api/v1/", include("apps.observability.urls")),
    path("api/v1/", include("apps.security.urls")),
    path("api/v1/", include("apps.public_site.urls")),
    path("api/v1/", include("apps.website_config.urls")),
    path("api/v1/", include("apps.academics.urls")),
    path("api/v1/", include("apps.people.urls")),
    path("api/v1/", include("apps.committees.urls")),
    path("api/v1/", include("apps.admissions.urls")),
    path("api/v1/", include("apps.payments.urls")),
    path("api/v1/", include("apps.exams.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
