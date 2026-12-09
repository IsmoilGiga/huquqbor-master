from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from app.views.core import health, spa


urlpatterns = [
    path("api/v1/", include("app.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("health/", health),
    path("django-admin/", admin.site.urls),
    re_path(r"^(?!api/|static/|assets/|django-admin/|health/).*$", spa),
]
