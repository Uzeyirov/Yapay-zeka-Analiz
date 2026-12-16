from django.contrib import admin, messages

from .models import AIErrorLog, AnalysisReport, Sector, Startup


@admin.register(Sector)
class SectorAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'is_active', 'created_at')
    list_filter = ('is_active',)
    list_editable = ('is_active',)
    search_fields = ('name', 'code')
    prepopulated_fields = {'code': ('name',)}


@admin.register(Startup)
class StartupAdmin(admin.ModelAdmin):
    list_display = ('name', 'sector', 'user', 'created_at')
    list_filter = ('sector',)
    search_fields = ('name', 'user__email')


@admin.register(AnalysisReport)
class AnalysisReportAdmin(admin.ModelAdmin):
    list_display = (
        'report_id_code', 'startup', 'girisimci_email', 'market_score',
        'accuracy', 'yayin_durumu', 'paylasim_izni', 'yayin_istek_tarihi',
    )
    list_filter = ('yayin_durumu',)
    search_fields = ('report_id_code', 'startup__name', 'startup__user__email')
    list_select_related = ('startup', 'startup__user')
    ordering = ('-yayin_istek_tarihi', '-created_at')
    # Yayın durumu yalnızca aşağıdaki işlemlerle değişir (izin kontrolü için)
    readonly_fields = (
        'is_approved', 'yayin_durumu', 'paylasim_izni',
        'yayin_istek_tarihi', 'inceleme_tarihi',
    )
    actions = ['raporlari_onayla', 'raporlari_reddet', 'yayindan_kaldir']

    @admin.display(description='Girişimci E-postası')
    def girisimci_email(self, obj):
        return obj.startup.user.email

    @admin.action(description='Seçili istekleri ONAYLA (yatırımcı panelinde yayınla)')
    def raporlari_onayla(self, request, queryset):
        onaylanan = atlanan = 0
        for rapor in queryset:
            # Yalnızca girişimcinin kendisinin gönderdiği (izinli) istekler
            if (
                rapor.yayin_durumu == AnalysisReport.YayinDurumu.BEKLEMEDE
                and rapor.paylasim_izni
            ):
                rapor.onayla()
                onaylanan += 1
            else:
                atlanan += 1
        self.message_user(request, f'{onaylanan} rapor yayınlandı.', messages.SUCCESS)
        if atlanan:
            self.message_user(
                request,
                f'{atlanan} rapor atlandı (bekleyen izinli istek değil).',
                messages.WARNING,
            )

    @admin.action(description='Seçili istekleri REDDET (neden: "Red Nedeni" alanı)')
    def raporlari_reddet(self, request, queryset):
        sayi = 0
        for rapor in queryset.filter(
            yayin_durumu=AnalysisReport.YayinDurumu.BEKLEMEDE
        ):
            rapor.reddet(rapor.red_nedeni)
            sayi += 1
        self.message_user(request, f'{sayi} rapor reddedildi.', messages.SUCCESS)

    @admin.action(description='Seçili raporları yatırımcı panelinden KALDIR')
    def yayindan_kaldir(self, request, queryset):
        sayi = 0
        for rapor in queryset.exclude(
            yayin_durumu=AnalysisReport.YayinDurumu.YOK
        ):
            rapor.istegi_geri_cek()
            sayi += 1
        self.message_user(request, f'{sayi} rapor yayından kaldırıldı.', messages.SUCCESS)


@admin.register(AIErrorLog)
class AIErrorLogAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'category', 'model_name', 'error_code',
        'duration', 'used_fallback', 'startup', 'created_at',
    )
    list_filter = ('category', 'used_fallback', 'model_name')
    search_fields = ('message', 'error_code', 'model_name', 'startup__name')
    readonly_fields = ('created_at',)