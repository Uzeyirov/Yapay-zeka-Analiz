from django.contrib.auth.models import User
from django.db import models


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

    def __str__(self):
        return (
            f'{self.startup.name} - Rapor ({self.report_id_code}) - Skor: '
            f'{self.market_score}'
        )
