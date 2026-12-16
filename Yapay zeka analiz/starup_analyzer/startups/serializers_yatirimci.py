from rest_framework import serializers

from .models import AnalysisReport


class YayinDurumuSerializer(serializers.ModelSerializer):
    """Girişimcinin kendi raporlarındaki yayın isteği durumu."""
    sektor = serializers.CharField(source='startup.sector.name', read_only=True)
    fikir_ozeti = serializers.CharField(
        source='startup.idea_summary', read_only=True
    )
    yayin_durumu_etiketi = serializers.CharField(
        source='get_yayin_durumu_display', read_only=True
    )

    class Meta:
        model = AnalysisReport
        fields = (
            'id', 'report_id_code', 'sektor', 'fikir_ozeti', 'market_score',
            'yayin_durumu', 'yayin_durumu_etiketi', 'red_nedeni',
            'yayin_istek_tarihi', 'created_at',
        )
        read_only_fields = fields


class YatirimciRaporListeSerializer(serializers.ModelSerializer):
    sektor_kodu = serializers.CharField(
        source='startup.sector.code', read_only=True
    )
    sektor_adi = serializers.CharField(
        source='startup.sector.name', read_only=True
    )
    fikir_ozeti = serializers.CharField(
        source='startup.idea_summary', read_only=True
    )
    skor_etiketi = serializers.CharField(source='score_label', read_only=True)
    girisimci_email = serializers.SerializerMethodField()

    class Meta:
        model = AnalysisReport
        fields = (
            'id', 'report_id_code', 'sektor_kodu', 'sektor_adi',
            'fikir_ozeti', 'market_score', 'skor_etiketi', 'accuracy',
            'created_at', 'girisimci_email',
        )
        read_only_fields = fields

    def get_girisimci_email(self, obj):
        # İzin yoksa e-posta hiçbir koşulda dışarı verilmez.
        if not obj.paylasim_izni:
            return None
        return obj.startup.user.email or None


class YatirimciRaporDetaySerializer(YatirimciRaporListeSerializer):
    hedef_kitle = serializers.CharField(
        source='startup.target_audience', read_only=True
    )
    gelir_modeli = serializers.CharField(
        source='startup.revenue_model', read_only=True
    )
    pazar_buyuklugu = serializers.CharField(
        source='market_size_assessment', read_only=True
    )
    rekabet_durumu = serializers.CharField(
        source='competition_assessment', read_only=True
    )
    finansal_ongoru = serializers.CharField(
        source='financial_forecast', read_only=True
    )

    class Meta(YatirimciRaporListeSerializer.Meta):
        fields = YatirimciRaporListeSerializer.Meta.fields + (
            'hedef_kitle', 'gelir_modeli', 'pazar_buyuklugu',
            'rekabet_durumu', 'finansal_ongoru',
        )
        read_only_fields = fields