from django.contrib import admin

from .models import AnalysisReport, Sector, Startup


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
        'report_id_code', 'startup', 'market_score', 'accuracy',
        'is_approved', 'created_at',
    )
    list_filter = ('is_approved',)
    list_editable = ('is_approved',)


from .models import AIErrorLog, AnalysisReport, Sector, Startup


@admin.register(AIErrorLog)
class AIErrorLogAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'category', 'model_name', 'error_code',
        'duration', 'used_fallback', 'startup', 'created_at',
    )
    list_filter = ('category', 'used_fallback', 'model_name')
    search_fields = ('message', 'error_code', 'model_name', 'startup__name')
    readonly_fields = ('created_at',)