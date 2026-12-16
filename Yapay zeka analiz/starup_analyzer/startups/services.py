import json
import os
import random
import re
import time

from django.db import IntegrityError, transaction
from django.db.models import Avg, Count
from google import genai
from google.genai import types
from google.genai.errors import APIError

from .models import AIErrorLog, AnalysisReport

# ----------------------------------------------------------------- Ayarlar
# Yedek modeller (hesabın model listesinde doğrulanmış adlar).
# Var olmayan model adı her denemede boşuna zaman harcar.
_YEDEK_MODELLER = ['gemini-3.5-flash-lite', 'gemini-2.5-flash']
_EN_FAZLA_MODEL = 2            # en fazla kaç model denenir
_TOPLAM_BUTCE_SN = 22.0        # tüm denemeler için üst sınır
_DENEME_ZAMAN_ASIMI_SN = 10.0  # tek deneme üst sınırı (Gemini API en az 10 sn kabul eder)
_MAX_CIKTI_TOKEN = 1024

# Hangi model hangi "düşünme" ayarı stilini kabul ediyor: bir kez bulunur, hatırlanır.
_DUSUNME_STILI: dict = {}

_YANIT_SEMASI = {
    'type': 'OBJECT',
    'properties': {
        'market_score': {'type': 'INTEGER'},
        'market_size_assessment': {'type': 'STRING'},
        'competition_assessment': {'type': 'STRING'},
        'financial_forecast': {'type': 'STRING'},
    },
    'required': [
        'market_score', 'market_size_assessment',
        'competition_assessment', 'financial_forecast',
    ],
}


def _candidate_models() -> list:
    tercih = (os.getenv('GEMINI_MODEL') or '').strip()
    modeller = [tercih] if tercih else []
    for m in _YEDEK_MODELLER:
        if m not in modeller:
            modeller.append(m)
    return modeller[:_EN_FAZLA_MODEL]


def _extract_json(text: str) -> dict:
    cleaned = (text or '').strip()
    cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s*```$', '', cleaned)
    match = re.search(r'\{.*\}', cleaned, flags=re.DOTALL)
    if not match:
        raise ValueError('LLM yanıtında geçerli JSON bulunamadı.')
    return json.loads(match.group(0))


# --------------------------------------------------------- Düşünme ayarı
def _dusunme_ayari(stil: str):
    """Gemini 3.x -> thinking_level, Gemini 2.5 -> thinking_budget (ikisi birlikte gönderilmez)."""
    if stil == 'seviye':
        seviye = getattr(types.ThinkingLevel, 'MINIMAL', 'MINIMAL')
        return types.ThinkingConfig(thinking_level=seviye)
    return types.ThinkingConfig(thinking_budget=0)


def _stil_sirasi(model_adi: str) -> list:
    hafiza = _DUSUNME_STILI.get(model_adi)
    if hafiza:
        return [hafiza]
    if '2.5' in model_adi:
        return ['butce']
    return ['seviye', 'butce']


def _config_olustur(stil: str, zaman_asimi_sn: float):
    return types.GenerateContentConfig(
        response_mime_type='application/json',
        response_schema=_YANIT_SEMASI,
        max_output_tokens=_MAX_CIKTI_TOKEN,
        thinking_config=_dusunme_ayari(stil),
        http_options=types.HttpOptions(timeout=int(zaman_asimi_sn * 1000)),
    )


# ------------------------------------------------------------- Hata kaydı
def _record_error(
    startup,
    *,
    model_name: str,
    category: str,
    error_code: str,
    message: str,
    raw_response: str = '',
    duration: float = 0.0,
    used_fallback: bool = True,
):
    """Hatayı AIErrorLog tablosuna yazar; yazılamazsa ana akışı bozmaz."""
    try:
        AIErrorLog.objects.create(
            startup=startup,
            model_name=(model_name or '')[:100],
            category=category,
            error_code=(str(error_code) if error_code is not None else '')[:64],
            message=str(message)[:2000],
            raw_response=(raw_response or '')[:4000],
            duration=round(max(0.0, float(duration)), 3),
            used_fallback=used_fallback,
        )
    except Exception:
        pass


def _fallback_analysis(startup, note: str = '') -> dict:
    sector_name = getattr(startup.sector, 'name', str(startup.sector))
    extra = f' ({note})' if note else ''
    return {
        'market_score': 70,
        'market_size_assessment': (
            f'{sector_name} sektörü için şu anda LLM yanıtı alınamadığından '
            f'temel değerlendirme oluşturuldu{extra}.'
        ),
        'competition_assessment': (
            f'{startup.target_audience} hedef kitlesi için rekabet analizi '
            'yeniden çalıştırılmalıdır.'
        ),
        'financial_forecast': (
            f'{startup.revenue_model} gelir modeli için finansal öngörü '
            'LLM yanıtı alındığında güncellenecektir.'
        ),
        'accuracy': None,
    }


# ----------------------------------------------------------------- Analiz
def _istem_olustur(startup) -> str:
    sektor_adi = getattr(startup.sector, 'name', str(startup.sector))
    sektor_kodu = getattr(startup.sector, 'code', str(startup.sector))
    return f"""
Sen bir girişim ve pazar analiz uzmanısın. Aşağıdaki girişimi Türkçe değerlendir.
Her metin alanı en fazla 2 cümle (en çok 45 kelime) olsun.

Ad: {startup.name}
Sektör: {sektor_adi} ({sektor_kodu})
Fikir: {startup.idea_summary}
Hedef kitle: {startup.target_audience}
Gelir modeli: {startup.revenue_model}

Alanlar: market_score (0-100 tam sayı), market_size_assessment (pazar büyüklüğü ve büyüme),
competition_assessment (rekabet ve farklılaşma), financial_forecast (gelir modeline göre finansal öngörü).
""".strip()


def analyze_startup(startup):
    """Girişimi LLM ile analiz eder, hataları loglar ve standart rapor sözlüğü döndürür."""
    api_key = (
        os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY') or ''
    ).strip()
    if not api_key:
        _record_error(
            startup,
            model_name=(os.getenv('GEMINI_MODEL') or 'none'),
            category=AIErrorLog.ErrorCategory.MISSING_API_KEY,
            error_code='NO_API_KEY',
            message='GEMINI_API_KEY veya GOOGLE_API_KEY ortam değişkeni tanımlı değil.',
            used_fallback=True,
        )
        return _fallback_analysis(startup, 'API anahtarı eksik')

    istem = _istem_olustur(startup)
    client = genai.Client(api_key=api_key)
    hatalar = []
    baslangic = time.perf_counter()

    for model_adi in _candidate_models():
        kalan = _TOPLAM_BUTCE_SN - (time.perf_counter() - baslangic)
        if kalan < _DENEME_ZAMAN_ASIMI_SN:
            break  # yeni bir tam deneme için süre kalmadı
        zaman_asimi = _DENEME_ZAMAN_ASIMI_SN
        stiller = _stil_sirasi(model_adi)

        for sira, stil in enumerate(stiller):
            deneme_baslangic = time.perf_counter()
            ham_metin = ''
            son_stil_mi = sira == len(stiller) - 1

            try:
                config = _config_olustur(stil, zaman_asimi)
            except Exception as exc:
                # SDK bu düşünme stilini desteklemiyor: sıradaki stili dene
                hatalar.append(f'{model_adi}: config ({type(exc).__name__})')
                continue

            try:
                yanit = client.models.generate_content(
                    model=model_adi, contents=istem, config=config,
                )
                gecen = time.perf_counter() - deneme_baslangic
                ham_metin = getattr(yanit, 'text', '') or ''
                ayrisan = _extract_json(ham_metin)

                puan = int(round(float(ayrisan.get('market_score', 70))))
                puan = max(0, min(100, puan))
                pazar = str(ayrisan.get('market_size_assessment') or '').strip()
                rekabet = str(ayrisan.get('competition_assessment') or '').strip()
                finans = str(ayrisan.get('financial_forecast') or '').strip()

                if not (pazar and rekabet and finans):
                    hatalar.append(f'{model_adi}: eksik alan')
                    _record_error(
                        startup, model_name=model_adi,
                        category=AIErrorLog.ErrorCategory.MISSING_FIELDS,
                        error_code='MISSING_FIELDS',
                        message='Model yanıtında zorunlu analiz alanlarından biri eksik.',
                        raw_response=ham_metin, duration=gecen,
                    )
                    break  # sıradaki modele geç

                _DUSUNME_STILI[model_adi] = stil
                return {
                    'market_score': puan,
                    'market_size_assessment': pazar,
                    'competition_assessment': rekabet,
                    'financial_forecast': finans,
                    'accuracy': None,
                }
            except (json.JSONDecodeError, ValueError) as exc:
                hatalar.append(f'{model_adi}: geçersiz JSON')
                _record_error(
                    startup, model_name=model_adi,
                    category=AIErrorLog.ErrorCategory.INVALID_JSON,
                    error_code='JSON_PARSE_ERROR', message=str(exc),
                    raw_response=ham_metin,
                    duration=time.perf_counter() - deneme_baslangic,
                )
                break
            except APIError as exc:
                kod = getattr(exc, 'code', '') or 'API_ERROR'
                hatalar.append(f'{model_adi}: {kod}')
                _record_error(
                    startup, model_name=model_adi,
                    category=AIErrorLog.ErrorCategory.API_ERROR,
                    error_code=kod, message=str(exc),
                    duration=time.perf_counter() - deneme_baslangic,
                )
                # 400: büyük ihtimalle düşünme ayarı reddedildi -> diğer stili dene
                if kod == 400 and not son_stil_mi:
                    continue
                break
            except Exception as exc:
                hatalar.append(f'{model_adi}: {type(exc).__name__}')
                _record_error(
                    startup, model_name=model_adi,
                    category=AIErrorLog.ErrorCategory.UNEXPECTED,
                    error_code=type(exc).__name__, message=str(exc),
                    duration=time.perf_counter() - deneme_baslangic,
                )
                break

    return _fallback_analysis(startup, ' | '.join(hatalar))


# ------------------------------------------------------------------ Rapor
def _new_report_code():
    return f'#ST-{random.randint(10000, 99999)}'


def create_report_for(startup):
    """Analizi çalıştırır, süreyi ölçer, benzersiz kodla raporu kaydeder."""
    start = time.perf_counter()
    result = analyze_startup(startup)
    duration = round(time.perf_counter() - start, 2)

    for _ in range(10):
        try:
            with transaction.atomic():
                return AnalysisReport.objects.create(
                    startup=startup,
                    query_duration=duration,
                    report_id_code=_new_report_code(),
                    **result,
                )
        except IntegrityError:
            continue
    raise RuntimeError('Benzersiz rapor kodu üretilemedi.')


def get_error_analytics():
    """Veritabanındaki AIErrorLog kayıtlarından hata analizi özeti üretir."""
    qs = AIErrorLog.objects.all()
    total_errors = qs.count()
    avg_duration = qs.aggregate(avg_d=Avg('duration'))['avg_d'] or 0.0

    by_category = list(
        qs.values('category')
        .annotate(count=Count('id'), avg_duration=Avg('duration'))
        .order_by('-count')
    )
    by_model = list(
        qs.values('model_name').annotate(count=Count('id')).order_by('-count')
    )
    recent_errors = list(
        qs.values(
            'id', 'model_name', 'category', 'error_code',
            'message', 'duration', 'used_fallback', 'created_at',
        )[:10]
    )

    return {
        'total_errors': total_errors,
        'average_error_duration': round(avg_duration, 3),
        'by_category': by_category,
        'by_model': by_model,
        'recent_errors': recent_errors,
    }