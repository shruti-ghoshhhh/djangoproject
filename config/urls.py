from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from complaints.views import landing_view

urlpatterns = [
    path('dj-admin/', admin.site.urls),
    path('', landing_view, name='landing'),
    path('accounts/', include('accounts.urls')),
    path('complaints/', include('complaints.urls')),
    path('dashboard/', include('dashboard.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
