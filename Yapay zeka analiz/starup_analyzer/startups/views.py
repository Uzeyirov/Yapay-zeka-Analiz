import json

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from django.shortcuts import render
from drf_spectacular.utils import (
    OpenApiParameter, extend_schema, extend_schema_view, inline_serializer,
)
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AnalysisReport, Sector, Startup
from .permissions import (
    ROLE_ADMIN, IsAdminRole, IsInvestorOrAdmin, get_role,
)
from .serializers import (
    AnalysisInputSerializer, AnalysisReportSerializer,
    LoginSerializer, RegisterSerializer, StartupSerializer, user_payload,
)
from .serializers_yatirimci import (
    YatirimciRaporDetaySerializer, YatirimciRaporListeSerializer,
    YayinDurumuSerializer,
)
from .services import create_report_for, get_error_analytics


# ---------------------------------------------------------------- Kimlik
USER_OUT = inline_serializer('UserOut', {
    'id': serializers.IntegerField(),
    'email': serializers.EmailField(),
    'name': serializers.CharField(),
    'role': serializers.CharField(),
})


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        request=RegisterSerializer, responses={201: USER_OUT}, tags=['auth']
    )
    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = s.save()
        return Response(user_payload(user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        request=LoginSerializer,
        responses={200: inline_serializer('LoginOut', {
            'access': serializers.CharField(),
            'refresh': serializers.CharField(),
            'user': USER_OUT,
        })},
        tags=['auth'],
    )
    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        email = s.validated_data['email'].lower()
        user = User.objects.filter(email__iexact=email).first()
        if (
            user is None
            or not user.is_active
            or not user.check_password(s.validated_data['password'])
        ):
            return Response(
                {'detail': 'E-posta veya parola hatalı.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        refresh = RefreshToken.for_user(user)
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': user_payload(user),
        })


class MeView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=USER_OUT, tags=['auth'])
    def get(self, request):
        return Response(user_payload(request.user))


# ------------------------------------------------------- Form / Dashboard
class SectorListView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses=inline_serializer('SectorOut', {
            'value': serializers.CharField(),
            'label': serializers.CharField(),
        }, many=True),
        tags=['analysis'],
    )
    def get(self, request):
        sectors = Sector.objects.filter(is_active=True)
        return Response([
            {'value': s.code, 'label': s.name}
            for s in sectors
        ])


class DashboardView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses=inline_serializer('DashboardOut', {
            'total_analyses': serializers.IntegerField(),
            'average_score': serializers.FloatField(),
            'average_duration': serializers.FloatField(),
            'recent': AnalysisReportSerializer(many=True),
        }),
        tags=['analysis'],
    )
    def get(self, request):
        reports = AnalysisReport.objects.filter(startup__user=request.user)
        agg = reports.aggregate(
            total=Count('id'),
            avg_score=Avg('market_score'),
            avg_duration=Avg('query_duration'),
        )
        recent = reports.select_related('startup', 'startup__sector')[:5]
        return Response({
            'total_analyses': agg['total'],
            'average_score': round(agg['avg_score'], 1) if agg['avg_score'] else 0,
            'average_duration': (
                round(agg['avg_duration'], 2) if agg['avg_duration'] else 0
            ),
            'recent': AnalysisReportSerializer(recent, many=True).data,
        })


class AnalysisCreateView(APIView):
    """Formu alır, girişimi kaydeder, analizi çalıştırır, raporu döndürür."""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=AnalysisInputSerializer,
        responses={201: AnalysisReportSerializer},
        tags=['analysis'],
    )
    def post(self, request):
        s = AnalysisInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        with transaction.atomic():
            startup = s.save(user=request.user)
            report = create_report_for(startup)
        return Response(
            AnalysisReportSerializer(report).data,
            status=status.HTTP_201_CREATED,
        )


class AIErrorAnalyticsView(APIView):
    """AI hata kayıtlarının özet analizini döndürür."""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminRole]

    @extend_schema(tags=['analysis'])
    def get(self, request):
        return Response(get_error_analytics())


# ------------------------------------------------------------ Girişimci
class StartupViewSet(viewsets.ModelViewSet):
    serializer_class = StartupSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Startup.objects.none()
        return Startup.objects.filter(user=self.request.user).select_related('sector')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ReportViewSet(viewsets.ReadOnlyModelViewSet):
    """Raporlar sadece okunur; skor dışarıdan yazılamaz."""
    serializer_class = AnalysisReportSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return AnalysisReport.objects.none()
        qs = AnalysisReport.objects.select_related('startup', 'startup__sector')
        if get_role(self.request.user) == ROLE_ADMIN:
            return qs
        return qs.filter(startup__user=self.request.user)

    @extend_schema(
        parameters=[OpenApiParameter('type', str, description='json | pdf')],
        responses={200: AnalysisReportSerializer},
    )
    @action(detail=True, methods=['get'], url_path='export')
    def export(self, request, pk=None):
        """GET /api/reports/<id>/export/?type=json"""
        report = self.get_object()
        kind = request.query_params.get('type', 'json')
        if kind != 'json':
            return Response(
                {'detail': 'PDF dışa aktarma henüz hazır değil.'},
                status=status.HTTP_501_NOT_IMPLEMENTED,
            )
        data = AnalysisReportSerializer(report).data
        resp = HttpResponse(
            json.dumps(data, ensure_ascii=False, indent=2),
            content_type='application/json; charset=utf-8',
        )
        resp['Content-Disposition'] = (
            f'attachment; filename="{report.report_id_code.lstrip("#")}.json"'
        )
        return resp

    # ---------------------------------------------- Yayın isteği akışı
    def _sahip_mi(self, request, rapor):
        return rapor.startup.user_id == request.user.id

    @extend_schema(
        request=inline_serializer('YayinIstegiIn', {
            'izin': serializers.BooleanField(),
        }),
        responses=YayinDurumuSerializer,
        tags=['yayin'],
    )
    @action(detail=True, methods=['post'], url_path='yayin-istegi')
    def yayin_istegi(self, request, pk=None):
        """Girişimci: raporumu ve e-postamı yatırımcılara göstermek için istek."""
        rapor = self.get_object()
        if not self._sahip_mi(request, rapor):
            return Response(
                {'detail': 'Bu rapor size ait değil.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if request.data.get('izin') not in (True, 'true', 'True', '1', 1):
            return Response(
                {'detail': 'Yayın isteği için e-posta paylaşım izni vermelisiniz.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        durum = AnalysisReport.YayinDurumu
        if rapor.yayin_durumu == durum.BEKLEMEDE:
            return Response(
                {'detail': 'İsteğiniz zaten onay bekliyor.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if rapor.yayin_durumu == durum.ONAYLANDI:
            return Response(
                {'detail': 'Rapor zaten yatırımcı panelinde yayında.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        rapor.yayin_istegi_gonder()
        return Response(YayinDurumuSerializer(rapor).data)

    @extend_schema(request=None, responses=YayinDurumuSerializer, tags=['yayin'])
    @action(detail=True, methods=['post'], url_path='istegi-geri-cek')
    def istegi_geri_cek(self, request, pk=None):
        """Girişimci: isteği geri çek / yayından kaldır."""
        rapor = self.get_object()
        if not self._sahip_mi(request, rapor):
            return Response(
                {'detail': 'Bu rapor size ait değil.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        rapor.istegi_geri_cek()
        return Response(YayinDurumuSerializer(rapor).data)

    @extend_schema(request=None, responses=AnalysisReportSerializer, tags=['yayin'])
    @action(
        detail=True, methods=['post'], permission_classes=[IsAdminRole]
    )
    def approve(self, request, pk=None):
        """Admin: bekleyen isteği onayla (approved=false ise yayından kaldırır)."""
        rapor = self.get_object()
        onay = request.data.get('approved', True) in (True, 'true', 'True', '1', 1)
        if not onay:
            rapor.istegi_geri_cek()
        elif (
            rapor.yayin_durumu != AnalysisReport.YayinDurumu.BEKLEMEDE
            or not rapor.paylasim_izni
        ):
            return Response(
                {'detail': 'Yalnızca girişimcinin izinli yayın isteği onaylanabilir.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        else:
            rapor.onayla()
        return Response(AnalysisReportSerializer(rapor).data)

    @extend_schema(
        request=inline_serializer('RedIn', {
            'neden': serializers.CharField(required=False),
        }),
        responses=YayinDurumuSerializer,
        tags=['yayin'],
    )
    @action(
        detail=True, methods=['post'], permission_classes=[IsAdminRole]
    )
    def reddet(self, request, pk=None):
        rapor = self.get_object()
        rapor.reddet(str(request.data.get('neden', '')))
        return Response(YayinDurumuSerializer(rapor).data)


class YayinRaporlarimView(APIView):
    """Girişimcinin kendi raporları ve yayın isteği durumları."""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=YayinDurumuSerializer(many=True), tags=['yayin'])
    def get(self, request):
        raporlar = AnalysisReport.objects.filter(
            startup__user=request.user
        ).select_related('startup', 'startup__sector')
        return Response(YayinDurumuSerializer(raporlar, many=True).data)


# ------------------------------------------------------------ Yatırımcı
@extend_schema_view(
    list=extend_schema(parameters=[
        OpenApiParameter('q', str, description='Sektör / özet / kod arama'),
        OpenApiParameter('sector', str, description='Sektör kodu'),
    ]),
)
class InvestorReportViewSet(viewsets.ReadOnlyModelViewSet):
    """Yalnızca admin onaylı ve girişimcinin e-posta iznini verdiği raporlar."""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsInvestorOrAdmin]

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return YatirimciRaporDetaySerializer
        return YatirimciRaporListeSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return AnalysisReport.objects.none()
        qs = AnalysisReport.objects.filter(
            yayin_durumu=AnalysisReport.YayinDurumu.ONAYLANDI,
            paylasim_izni=True,
        ).select_related('startup', 'startup__sector', 'startup__user')
        sector = self.request.query_params.get('sector')
        if sector:
            qs = qs.filter(startup__sector__code=sector)
        q = (self.request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(
                Q(startup__idea_summary__icontains=q)
                | Q(startup__sector__name__icontains=q)
                | Q(startup__sector__code__icontains=q)
                | Q(report_id_code__icontains=q)
            )
        return qs.order_by('-market_score')


def index_view(request):
    return render(request, 'index.html')