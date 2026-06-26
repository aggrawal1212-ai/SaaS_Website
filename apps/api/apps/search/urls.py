from django.urls import path

from .views import PublicSearchView, ReindexView

urlpatterns = [
    path("search/reindex/", ReindexView.as_view(), name="search-reindex"),
    path("public/<slug:tenant_slug>/search/", PublicSearchView.as_view(), name="public-search"),
]
