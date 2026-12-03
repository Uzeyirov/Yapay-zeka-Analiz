import json
import os
import random
import re
import time

from django.db import IntegrityError, transaction
from google import genai
from google.genai import types
from google.genai.errors import APIError

from .models import AnalysisReport

_FALLBACK_MODELS = [
    'gemini-3.8-flash',
    'gemini-3.7-flash',
    'gemini-3.6-flash',
    'gemini-3.5-flash',
    'gemini-3.1-flash-lite',
]


def _candidate_models() -> list[str]:
    preferred = (os.getenv('GEMINI_MODEL') or '').strip()
    models = []
    if preferred:
        models.append(preferred)
    for m in _FALLBACK_MODELS:
        if m not in models:
            models.append(m)
    return models


def _extract_json(text: str) -> dict:
    cleaned = (text or '').strip()
    cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s*```$', '', cleaned)
    match = re.search(r'\{.*\}', cleaned, flags=re.DOTALL)
    if not match:
        raise ValueError('LLM yanıtında geçerli JSON bulunamadı.')
    return json.loads(match.group(0))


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


def analyze_startup(startup):
    """Girişimi LLM ile analiz eder ve standart rapor sözlüğü döndürür."""
    api_key = (
        os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY') or ''
    ).strip()
    if not api_key:
        return _fallback_analysis(startup, 'API anahtarı eksik')

    sector_name = getattr(startup.sector, 'name', str(startup.sector))
    sector_code = getattr(startup.sector, 'code', str(startup.sector))

    prompt = f"""
Sen deneyimli bir girişim ve pazar analiz uzmanısın. Aşağıdaki girişim bilgilerini Türkçe olarak analiz et
ve YALNIZ geçerli bir JSON nesnesi döndür (başka hiçbir açıklama yazma).

Girişim Adı: {startup.name}
Sektör: {sector_name} ({sector_code})
İş Fikri Özeti: {startup.idea_summary}
Hedef Kitle: {startup.target_audience}
Gelir Modeli: {startup.revenue_model}

JSON formatı tam olarak şöyle olmalı:
{{
  "market_score": <0 ile 100 arasında tam sayı>,
  "market_size_assessment": "<Türkçe pazar büyüklüğü ve büyüme potansiyeli değerlendirmesi>",
  "competition_assessment": "<Türkçe rekabet durumu ve farklılaşma analizi>",
  "financial_forecast": "<Türkçe gelir modeline göre finansal öngörü>"
}}
""".strip()

    client = genai.Client(api_key=api_key)
    last_error = ''

    for model_name in _candidate_models():
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.3,
                    response_mime_type='application/json',
                ),
            )
            parsed = _extract_json(response.text)

            raw_score = parsed.get('market_score', 70)
            score = int(round(float(raw_score)))
            score = max(0, min(100, score))

            market_size = str(parsed.get('market_size_assessment') or '').strip()
            competition = str(parsed.get('competition_assessment') or '').strip()
            financial = str(parsed.get('financial_forecast') or '').strip()

            if not (market_size and competition and financial):
                last_error = f'{model_name}: eksik alan'
                continue

            return {
                'market_score': score,
                'market_size_assessment': market_size,
                'competition_assessment': competition,
                'financial_forecast': financial,
                'accuracy': None,
            }
        except APIError as exc:
            last_error = f'{model_name}: {exc.code}'
            continue
        except Exception as exc:
            last_error = f'{model_name}: {type(exc).__name__}'
            continue

    return _fallback_analysis(startup, last_error)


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

_FALLBACK_MODELS = [
    'gemini-3.8-flash',
    'gemini-3.7-flash',
    'gemini-3.6-flash',
    'gemini-3.5-flash',
    'gemini-3.1-flash-lite',
]


def _candidate_models() -> list[str]:
    preferred = (os.getenv('GEMINI_MODEL') or '').strip()
    models = []
    if preferred:
        models.append(preferred)
    for m in _FALLBACK_MODELS:
        if m not in models:
            models.append(m)
    return models


def _extract_json(text: str) -> dict:
    cleaned = (text or '').strip()
    cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s*```$', '', cleaned)
    match = re.search(r'\{.*\}', cleaned, flags=re.DOTALL)
    if not match:
        raise ValueError('LLM yanıtında geçerli JSON bulunamadı.')
    return json.loads(match.group(0))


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
    """Xətanı verilənlər bazasında AIErrorLog cədvəlinə yazır."""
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
        # Log yazarkən belə əsas proses dayanmamalıdır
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


def analyze_startup(startup):
    """Girişimi LLM ilə analiz edir, xətaları bazada loglayır və standart rapor qaytarır."""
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

    sector_name = getattr(startup.sector, 'name', str(startup.sector))
    sector_code = getattr(startup.sector, 'code', str(startup.sector))

    prompt = f"""
Sen deneyimli bir girişim ve pazar analiz uzmanısın. Aşağıdaki girişim bilgilerini Türkçe olarak analiz et
ve YALNIZ geçerli bir JSON nesnesi döndür (başka hiçbir açıklama yazma).

Girişim Adı: {startup.name}
Sektör: {sector_name} ({sector_code})
İş Fikri Özeti: {startup.idea_summary}
Hedef Kitle: {startup.target_audience}
Gelir Modeli: {startup.revenue_model}

JSON formatı tam olarak şöyle olmalı:
{{
  "market_score": <0 ile 100 arasında tam sayı>,
  "market_size_assessment": "<Türkçe pazar büyüklüğü ve büyüme potansiyeli değerlendirmesi>",
  "competition_assessment": "<Türkçe rekabet durumu ve farklılaşma analizi>",
  "financial_forecast": "<Türkçe gelir modeline göre finansal öngörü>"
}}
""".strip()

    client = genai.Client(api_key=api_key)
    last_error = ''

    for model_name in _candidate_models():
        attempt_start = time.perf_counter()
        raw_text = ''
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.3,
                    response_mime_type='application/json',
                ),
            )
            elapsed = time.perf_counter() - attempt_start
            raw_text = getattr(response, 'text', '') or ''
            parsed = _extract_json(raw_text)

            raw_score = parsed.get('market_score', 70)
            score = int(round(float(raw_score)))
            score = max(0, min(100, score))

            market_size = str(parsed.get('market_size_assessment') or '').strip()
            competition = str(parsed.get('competition_assessment') or '').strip()
            financial = str(parsed.get('financial_forecast') or '').strip()

            if not (market_size and competition and financial):
                last_error = f'{model_name}: eksik alan'
                _record_error(
                    startup,
                    model_name=model_name,
                    category=AIErrorLog.ErrorCategory.MISSING_FIELDS,
                    error_code='MISSING_FIELDS',
                    message='Model yanıtında zorunlu analiz alanlarından biri eksik.',
                    raw_response=raw_text,
                    duration=elapsed,
                    used_fallback=True,
                )
                continue

            return {
                'market_score': score,
                'market_size_assessment': market_size,
                'competition_assessment': competition,
                'financial_forecast': financial,
                'accuracy': None,
            }
        except (json.JSONDecodeError, ValueError) as exc:
            elapsed = time.perf_counter() - attempt_start
            last_error = f'{model_name}: geçersiz JSON'
            _record_error(
                startup,
                model_name=model_name,
                category=AIErrorLog.ErrorCategory.INVALID_JSON,
                error_code='JSON_PARSE_ERROR',
                message=str(exc),
                raw_response=raw_text,
                duration=elapsed,
                used_fallback=True,
            )
            continue
        except APIError as exc:
            elapsed = time.perf_counter() - attempt_start
            code = getattr(exc, 'code', '') or 'API_ERROR'
            last_error = f'{model_name}: {code}'
            _record_error(
                startup,
                model_name=model_name,
                category=AIErrorLog.ErrorCategory.API_ERROR,
                error_code=code,
                message=str(exc),
                raw_response=raw_text,
                duration=elapsed,
                used_fallback=True,
            )
            continue
        except Exception as exc:
            elapsed = time.perf_counter() - attempt_start
            last_error = f'{model_name}: {type(exc).__name__}'
            _record_error(
                startup,
                model_name=model_name,
                category=AIErrorLog.ErrorCategory.UNEXPECTED,
                error_code=type(exc).__name__,
                message=str(exc),
                raw_response=raw_text,
                duration=elapsed,
                used_fallback=True,
            )
            continue

    return _fallback_analysis(startup, last_error)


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
        qs.values('model_name')
        .annotate(count=Count('id'))
        .order_by('-count')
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