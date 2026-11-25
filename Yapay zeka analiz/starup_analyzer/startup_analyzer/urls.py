from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from startups.views import index_view  # <-- EKLE

urlpatterns = [
    path('', index_view, name='home'),  # <-- ANA SAYFA ROTASI
    path('admin/', admin.site.urls),
    path('api/', include('startups.urls')),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(url_name='schema'),
        name='swagger-ui',
    ),
]