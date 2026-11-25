# Kurulum (Sırayla)

1. Paketler:
   pip install djangorestframework-simplejwt google-genai

2. `startups/` içindeki dosyaların üzerine bu klasörden kopyalayın:
   models.py, serializers.py, views.py, urls.py, admin.py, permissions.py, services.py, tests.py, apps.py
   (proje `urls.py` değişmedi, mevcut hali doğrudur)

3. `settings.py` ayarları:
   INSTALLED_APPS içinde `'rest_framework'`, `'drf_spectacular'`, `'startups'` olmalıdır.

   REST_FRAMEWORK = {
       'DEFAULT_AUTHENTICATION_CLASSES': (
           'rest_framework_simplejwt.authentication.JWTAuthentication',
       ),
       'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
   }

   TEMPLATES -> `'DIRS': [BASE_DIR / 'templates']`
   `index.html` dosyasını `<proje>/templates/index.html` olarak yerleştirin.

4. `.env` dosyası (proje ana dizininde):
   GEMINI_API_KEY=api_anahtariniz
   GEMINI_MODEL=gemini-3.8-flash

5. Migration:
   python manage.py makemigrations startups
   python manage.py migrate

6. Test:
   python manage.py test startups

7. Yönetici hesabı (yatırımcı paneli onayı için):
   python manage.py createsuperuser   # e-posta alanını DOLDURUN
   Admin panelinde Analysis reports > "Yatırımcı Panelinde Yayınla" kutusunu işaretleyin.

Not: Giriş e-posta ile yapılır. Admin'den elle açılan kullanıcılarda e-posta alanı boşsa giriş yapılamaz.
