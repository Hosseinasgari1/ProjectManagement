from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core import views as core_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('fiscal-year/select/', core_views.fiscal_year_select, name='fiscal_year_select'),
    path('fiscal-year/manage/', core_views.fiscal_year_manage, name='fiscal_year_manage'),
    path('settings/', core_views.settings_view, name='settings'),
    path('demo/reset/', core_views.demo_reset_view, name='demo_reset'),
    path('', core_views.dashboard_view, name='dashboard'),
    path('agreements/', include('agreements.urls')),
    path('engineers/', include('engineers.urls')),
    path('technical/', include('technical.urls')),
    path('reports/', include('finance.urls')),
    path('notifications/', include('activities.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
