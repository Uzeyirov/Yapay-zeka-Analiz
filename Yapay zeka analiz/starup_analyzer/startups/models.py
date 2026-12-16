from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class Sector(models.Model):
    code = models.SlugField(
        max_length=50, unique=True, verbose_name='Sektör Kodu'
    )  # Örn: fintech, logistics
    name = models.CharField(
        max_length=100, unique=True, verbose_name='Sektör Adı'
    )  # Örn: FinTech / Finans
    is_active = models.BooleanField(default=True, verbose_name='Aktif')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Oluşturulma Tarihi')

    class Meta:
        ordering = ['name']
        verbose_name = 'Sektör'
        verbose_name_plural = 'Sektörler'

    def __str__(self):
        return self.name


class Startup(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, verbose_name='Girişimci'
    )
    name = models.CharField(
        max_length=255, verbose_name='Girişim Adı'
    )
    sector = models.ForeignKey(
        Sector,
        on_delete=models.PROTECT,
        related_name='startups',
        verbose_name='Sektör',
    )
    idea_summary = models.TextField(
        verbose_name='İş Fikri Özeti'
    )
    target_audience = models.CharField(
        max_length=255, verbose_name='Hedef Kitle'
    )
    revenue_model = models.CharField(
        max_length=255, verbose_name='Gelir Modeli'
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name='Oluşturulma Tarihi'
    )

    class Meta:
        verbose_name = 'Girişim'
        verbose_name_plural = 'Girişimler'

    def __str__(self):
        return self.name


class AnalysisReport(models.Model):
    class YayinDurumu(models.TextChoices):
        YOK = 'yok', 'İstek Yok'
        BEKLEMEDE = 'beklemede', 'Onay Bekliyor'
        ONAYLANDI = 'onaylandi', 'Yayında'
        REDDEDILDI = 'reddedildi', 'Reddedildi'

    startup = models.ForeignKey(
        Startup,
        on_delete=models.CASCADE,
        related_name='reports',
        verbose_name='Girişim',
    )
    market_score = models.IntegerField(verbose_name='Pazar Uyum Skoru')
    query_duration = models.FloatField(verbose_name='Sorgu Süresi (sn)')
    market_size_assessment = models.TextField(
        verbose_name='Pazar Büyüklüğü Değerlendirmesi'
    )
    competition_assessment = models.TextField(
        verbose_name='Rekabet Durumu Değerlendirmesi'
    )
    financial_forecast = models.TextField(verbose_name='Finansal Öngörü')
    report_id_code = models.CharField(
        max_length=50, unique=True, verbose_name='Rapor Kodu'
    )
    accuracy = models.FloatField(
        null=True, blank=True, verbose_name='Tahmin Doğruluğu (%)'
    )
    is_approved = models.BooleanField(
        default=False, verbose_name='Yatırımcı Panelinde Yayınla'
    )
    # --- Yayın isteği akışı: girişimci ister -> admin onaylar -> yatırımcı görür
    yayin_durumu = models.CharField(
        max_length=20,
        choices=YayinDurumu.choices,
        default=YayinDurumu.YOK,
        db_index=True,
        verbose_name='Yayın Durumu',
    )
    paylasim_izni = models.BooleanField(
        default=False, verbose_name='E-posta Paylaşım İzni'
    )
    yayin_istek_tarihi = models.DateTimeField(
        null=True, blank=True, verbose_name='Yayın İsteği Tarihi'
    )
    inceleme_tarihi = models.DateTimeField(
        null=True, blank=True, verbose_name='Admin İnceleme Tarihi'
    )
    red_nedeni = models.CharField(
        max_length=500, blank=True, default='', verbose_name='Red Nedeni'
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name='Rapor Tarihi'
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Analiz Raporu'
        verbose_name_plural = 'Analiz Raporları'

    @property
    def score_label(self):
        if self.market_score >= 80:
            return 'Güçlü Pazar Potansiyeli'
        if self.market_score >= 60:
            return 'Orta Pazar Potansiyeli'
        return 'Zayıf Pazar Potansiyeli'

    # ------------------------------------------------ Yayın akışı
    def _durum_guncelle(self, **alanlar):
        for ad, deger in alanlar.items():
            setattr(self, ad, deger)
        self.save(update_fields=list(alanlar.keys()))

    def yayin_istegi_gonder(self):
        """Girişimci izin verir ve admin onayına gönderir."""
        self._durum_guncelle(
            yayin_durumu=self.YayinDurumu.BEKLEMEDE,
            paylasim_izni=True,
            yayin_istek_tarihi=timezone.now(),
            inceleme_tarihi=None,
            red_nedeni='',
            is_approved=False,
        )

    def onayla(self):
        """Admin onayı. İzin yoksa asla yayınlanmaz."""
        if not self.paylasim_izni:
            raise ValueError('Girişimci paylaşım izni vermemiş.')
        self._durum_guncelle(
            yayin_durumu=self.YayinDurumu.ONAYLANDI,
            is_approved=True,
            inceleme_tarihi=timezone.now(),
            red_nedeni='',
        )

    def reddet(self, neden=''):
        self._durum_guncelle(
            yayin_durumu=self.YayinDurumu.REDDEDILDI,
            is_approved=False,
            paylasim_izni=False,
            inceleme_tarihi=timezone.now(),
            red_nedeni=(neden or '')[:500],
        )

    def istegi_geri_cek(self):
        """Girişimci isteğini geri çeker ya da yayından kaldırır."""
        self._durum_guncelle(
            yayin_durumu=self.YayinDurumu.YOK,
            is_approved=False,
            paylasim_izni=False,
            yayin_istek_tarihi=None,
        )

    def __str__(self):
        return (
            f'{self.startup.name} - Rapor ({self.report_id_code}) - Skor: '
            f'{self.market_score}'
        )


class AIErrorLog(models.Model):
    class ErrorCategory(models.TextChoices):
        MISSING_API_KEY = 'missing_api_key', 'API Anahtarı Eksik'
        API_ERROR = 'api_error', 'Gemini API Hatası'
        INVALID_JSON = 'invalid_json', 'Geçersiz JSON / Parse Hatası'
        MISSING_FIELDS = 'missing_fields', 'Eksik Yanıt Alanları'
        UNEXPECTED = 'unexpected', 'Beklenmeyen Hata'

    startup = models.ForeignKey(
        Startup,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ai_error_logs',
        verbose_name='Girişim',
    )
    model_name = models.CharField(
        max_length=100, blank=True, default='', verbose_name='Model Adı'
    )
    category = models.CharField(
        max_length=32,
        choices=ErrorCategory.choices,
        default=ErrorCategory.UNEXPECTED,
        verbose_name='Hata Kategorisi',
    )
    error_code = models.CharField(
        max_length=64, blank=True, default='', verbose_name='Hata Kodu'
    )
    message = models.TextField(verbose_name='Hata Detayı')
    raw_response = models.TextField(
        blank=True, default='', verbose_name='Ham Model Yanıtı'
    )
    duration = models.FloatField(default=0.0, verbose_name='Süre (sn)')
    used_fallback = models.BooleanField(
        default=True, verbose_name='Fallback Kullanıldı'
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name='Oluşturulma Tarihi'
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'AI Hata Kaydı'
        verbose_name_plural = 'AI Hata Kayıtları'

    def __str__(self):
        return f'[{self.category}] {self.model_name or "N/A"} - {self.error_code or "ERR"}'