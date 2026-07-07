from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("dashboard.urls")),
    path("inbox/", include("inbox.urls")),
    path("calendar/", include("calendarapp.urls")),
    path("knowledge/", include("knowledge.urls")),
    path("activity/", include("activity.urls")),
    path("customers/", include("customers.urls")),
    path("drafts/", include("drafts.urls")),
    path("analytics/", include("analytics.urls")),
    path("quotations/", include("quotations.urls")),
    path("settings/", include("workspace.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
