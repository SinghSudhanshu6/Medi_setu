"""MediSetu URL configuration — wires every app's routes together."""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('i18n/', include('django.conf.urls.i18n')),
    path('', RedirectView.as_view(pattern_name='accounts:login', permanent=False)),

    path('accounts/', include('accounts.urls')),
    path('visits/', include('visits.urls')),
    path('casesheet/', include('casesheet.urls')),
    path('chat/', include('chatassistant.urls')),
    path('documents/', include('documents.urls')),
    path('prescriptions/', include('prescriptions.urls')),
    path('pharmacy/', include('pharmacy.urls')),
    path('qraccess/', include('qraccess.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
