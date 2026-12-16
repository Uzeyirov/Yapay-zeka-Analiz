from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AIErrorAnalyticsView, AnalysisCreateView, DashboardView,
    InvestorReportViewSet, LoginView, MeView, RegisterView, ReportViewSet,
    SectorListView, StartupViewSet, YayinRaporlarimView,
)

router = DefaultRouter()
router.register(r'startups', StartupViewSet, basename='startup')
router.register(r'reports', ReportViewSet, basename='report')
router.register(
    r'investor/reports', InvestorReportViewSet, basename='investor-report'
)

urlpatterns = [
    path('auth/register/', RegisterView.as_view(), name='register'),
    path('auth/login/', LoginView.as_view(), name='login'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('me/', MeView.as_view(), name='me'),
    path('sectors/', SectorListView.as_view(), name='sectors'),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('analyses/', AnalysisCreateView.as_view(), name='analysis-create'),
    path(
        'ai/error-analytics/',
        AIErrorAnalyticsView.as_view(),
        name='ai-error-analytics',
    ),
    path(
        'yayin/raporlarim/',
        YayinRaporlarimView.as_view(),
        name='yayin-raporlarim',
    ),
    path('', include(router.urls)),
]