"""Gemini ayarlarını tek tek sınar. Kullanım: proje kök dizininde  python teshis_gemini.py"""
import importlib.metadata
import os
import time
from pathlib import Path


def env_oku():
    for ad in ('.env', '_env'):
        yol = Path(ad)
        if yol.exists():
            for satir in yol.read_text(encoding='utf-8').splitlines():
                satir = satir.strip()
                if satir and not satir.startswith('#') and '=' in satir:
                    anahtar, deger = satir.split('=', 1)
                    os.environ.setdefault(anahtar.strip(), deger.strip().strip('"\''))
            print(f'[{ad}] okundu')
            return
    print('UYARI: .env / _env bulunamadı (çalışma dizini:', Path.cwd(), ')')


env_oku()
from google import genai  # noqa: E402
from google.genai import types  # noqa: E402

print('google-genai sürümü:', importlib.metadata.version('google-genai'))
api_key = (os.getenv('GEMINI_API_KEY') or '').strip()
model = (os.getenv('GEMINI_MODEL') or 'gemini-flash-latest').strip()
print('Anahtar var mı:', bool(api_key), '| Model:', model)
istemci = genai.Client(api_key=api_key)

print('\n--- Kullanılabilir flash modelleri ---')
try:
    for m in istemci.models.list():
        eylemler = getattr(m, 'supported_actions', None) or []
        if 'flash' in m.name and 'generateContent' in eylemler:
            print(' ', m.name.replace('models/', ''))
except Exception as exc:
    print('Liste alınamadı:', type(exc).__name__, str(exc)[:200])

SEMA = {
    'type': 'OBJECT',
    'properties': {
        'market_score': {'type': 'INTEGER'},
        'market_size_assessment': {'type': 'STRING'},
        'competition_assessment': {'type': 'STRING'},
        'financial_forecast': {'type': 'STRING'},
    },
    'required': ['market_score', 'market_size_assessment',
                 'competition_assessment', 'financial_forecast'],
}
ISTEM = ('Bir yemek paylaşım girişimini (B2C) Türkçe değerlendir. Her alan en fazla 2 cümle. '
         'Alanlar: market_score (0-100), market_size_assessment, competition_assessment, financial_forecast.')

seviye = getattr(types.ThinkingLevel, 'MINIMAL', 'MINIMAL') if hasattr(types, 'ThinkingLevel') else 'MINIMAL'
testler = [
    ('1) ayarsız (düz)', lambda: types.GenerateContentConfig()),
    ('2) + JSON mime', lambda: types.GenerateContentConfig(response_mime_type='application/json')),
    ('3) + JSON mime + şema', lambda: types.GenerateContentConfig(
        response_mime_type='application/json', response_schema=SEMA)),
    ('4) + thinking_level=MINIMAL', lambda: types.GenerateContentConfig(
        response_mime_type='application/json',
        thinking_config=types.ThinkingConfig(thinking_level=seviye))),
    ('5) + thinking_budget=0', lambda: types.GenerateContentConfig(
        response_mime_type='application/json',
        thinking_config=types.ThinkingConfig(thinking_budget=0))),
    ('6) + max_output_tokens=1024', lambda: types.GenerateContentConfig(
        response_mime_type='application/json', max_output_tokens=1024)),
    ('7) + timeout 6000ms', lambda: types.GenerateContentConfig(
        response_mime_type='application/json', http_options=types.HttpOptions(timeout=6000))),
]

print(f'\n--- Testler ({model}) ---')
for ad, config_uret in testler:
    baslangic = time.perf_counter()
    try:
        yanit = istemci.models.generate_content(model=model, contents=ISTEM, config=config_uret())
        sure = time.perf_counter() - baslangic
        print(f'OK    {sure:5.1f} sn  {ad}  | yanıt uzunluğu: {len(yanit.text or "")}')
    except Exception as exc:
        sure = time.perf_counter() - baslangic
        print(f'HATA  {sure:5.1f} sn  {ad}  | {type(exc).__name__}: {str(exc)[:160]}')
print('\nBitti. Bu çıktıyı olduğu gibi paylaşın (API anahtarı çıktıda yok).')