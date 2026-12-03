from django.contrib.auth.models import User
from rest_framework import serializers

from .models import AnalysisReport, Sector, Startup
from .permissions import SELF_REGISTER_ROLES, get_role, set_role


class AnalysisReportSerializer(serializers.ModelSerializer):
    """Girişimcinin kendi raporu (tam detay)."""
    startup_name = serializers.CharField(source='startup.name', read_only=True)
    sector = serializers.CharField(source='startup.sector.code', read_only=True)
    sector_label = serializers.CharField(
        source='startup.sector.name', read_only=True
    )
    score_label = serializers.CharField(read_only=True)

    class Meta:
        model = AnalysisReport
        fields = [
            'id', 'report_id_code', 'startup', 'startup_name', 'sector',
            'sector_label', 'market_score', 'score_label', 'query_duration',
            'market_size_assessment', 'competition_assessment',
            'financial_forecast', 'accuracy', 'is_approved', 'created_at',
        ]


class StartupSerializer(serializers.ModelSerializer):
    reports = AnalysisReportSerializer(many=True, read_only=True)
    sector = serializers.SlugRelatedField(
        slug_field='code', queryset=Sector.objects.filter(is_active=True)
    )
    sector_label = serializers.CharField(source='sector.name', read_only=True)

    class Meta:
        model = Startup
        fields = '__all__'
        read_only_fields = ('user',)


class AnalysisInputSerializer(serializers.ModelSerializer):
    """Analiz formunun gönderdiği alanlar."""
    sector = serializers.SlugRelatedField(
        slug_field='code', queryset=Sector.objects.filter(is_active=True)
    )

    class Meta:
        model = Startup
        fields = [
            'name', 'sector', 'idea_summary', 'target_audience', 'revenue_model'
        ]


class InvestorReportListSerializer(serializers.ModelSerializer):
    """Yatırımcı kartı: girişim adı ve sahibi KASITLI olarak yok (anonim)."""
    sector = serializers.CharField(source='startup.sector.code', read_only=True)
    sector_label = serializers.CharField(
        source='startup.sector.name', read_only=True
    )
    summary = serializers.CharField(
        source='startup.idea_summary', read_only=True
    )

    class Meta:
        model = AnalysisReport
        fields = [
            'id', 'report_id_code', 'sector', 'sector_label', 'summary',
            'market_score', 'accuracy', 'created_at',
        ]


class InvestorReportDetailSerializer(InvestorReportListSerializer):

    class Meta(InvestorReportListSerializer.Meta):
        fields = InvestorReportListSerializer.Meta.fields + [
            'market_size_assessment', 'competition_assessment',
            'financial_forecast',
        ]


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(choices=SELF_REGISTER_ROLES)

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('Bu e-posta zaten kayıtlı.')
        return value

    def create(self, data):
        user = User.objects.create_user(
            username=data['email'],
            email=data['email'],
            password=data['password'],
            first_name=data['full_name'],
        )
        set_role(user, data['role'])
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


def user_payload(user):
    return {
        'id': user.id,
        'email': user.email,
        'name': user.first_name or user.username,
        'role': get_role(user),
    }


import re


class AnalysisInputSerializer(serializers.ModelSerializer):
    """Analiz formunun gönderdiği alanlar ve girdi doğrulama."""
    sector = serializers.SlugRelatedField(
        slug_field='code', queryset=Sector.objects.filter(is_active=True)
    )

    class Meta:
        model = Startup
        fields = [
            'name', 'sector', 'idea_summary', 'target_audience', 'revenue_model'
        ]

    def _clean_text(self, value: str, field_label: str, min_len: int) -> str:
        cleaned = re.sub(r'\s+', ' ', (value or '')).strip()
        if len(cleaned) < min_len:
            raise serializers.ValidationError(
                f'{field_label} en az {min_len} karakter olmalıdır.'
            )
        # Yalnız simvol/durğu işarələrindən ibarət mənasız girişləri bloklayır
        if not re.search(r'[A-Za-zÇĞİÖŞÜƏçğıöşüə0-9]{2,}', cleaned):
            raise serializers.ValidationError(
                f'{field_label} anlamlı metin içermelidir.'
            )
        return cleaned

    def validate_name(self, value):
        return self._clean_text(value, 'Girişim adı', min_len=2)

    def validate_idea_summary(self, value):
        return self._clean_text(value, 'İş fikri özeti', min_len=20)

    def validate_target_audience(self, value):
        return self._clean_text(value, 'Hedef kitle', min_len=3)

    def validate_revenue_model(self, value):
        return self._clean_text(value, 'Gelir modeli', min_len=3)