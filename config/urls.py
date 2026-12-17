from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("portal.urls")),
]
# Serve uploaded media in development and on Railway. In production, point
# MEDIA_ROOT at a mounted persistent Railway Volume (recommended: /data/media).
# Django's static-file server is used here because this project has no external
# object-storage provider configured. The path is constrained by django's
# safe_join inside django.views.static.serve.
urlpatterns += [
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]
