from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from .models import Sector
from .permissions import ROLE_ADMIN, set_role

FORM = {
    'name': 'EcoLogix Lojistik',
    'sector': 'logistics',
    'idea_summary': 'Rotalama algoritmalarıyla şehir içi dağıtımda yakıt '
                    'tasarrufu sağlayan B2B SaaS platformu, çok detaylı.',
    'target_audience': 'E-ticaret firmaları',
    'revenue_model': 'Aylık Abonelik (SaaS)',
}


class BaseCase(APITestCase):

    def setUp(self):
        super().setUp()
        Sector.objects.get_or_create(
            code='logistics',
            defaults={'name': 'Lojistik & Tedarik', 'is_active': True},
        )

    def register(self, email, role='girisimci'):
        return self.client.post('/api/auth/register/', {
            'full_name': 'Test Kişi', 'email': email,
            'password': 'Sifre12345', 'role': role,
        }, format='json')

    def login(self, email):
        r = self.client.post('/api/auth/login/', {
            'email': email, 'password': 'Sifre12345'}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + r.data['access'])
        return r.data

    def logout(self):
        self.client.credentials()


class AuthTests(BaseCase):

    def test_register_and_login_returns_role(self):
        self.assertEqual(self.register('a@x.com').status_code, 201)
        data = self.login('a@x.com')
        self.assertEqual(data['user']['role'], 'girisimci')

    def test_investor_role(self):
        self.register('inv@x.com', 'yatirimci')
        self.assertEqual(self.login('inv@x.com')['user']['role'], 'yatirimci')

    def test_cannot_self_register_as_admin(self):
        self.assertEqual(self.register('h@x.com', 'yonetici').status_code, 400)

    def test_duplicate_email_rejected(self):
        self.register('a@x.com')
        self.assertEqual(self.register('A@x.com').status_code, 400)

    def test_wrong_password(self):
        self.register('a@x.com')
        r = self.client.post('/api/auth/login/', {
            'email': 'a@x.com', 'password': 'yanlis123'}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_unauthenticated_blocked(self):
        for url in ('/api/dashboard/', '/api/me/', '/api/reports/',
                    '/api/sectors/', '/api/investor/reports/'):
            self.assertEqual(self.client.get(url).status_code, 401, url)


class AnalysisTests(BaseCase):

    def test_create_analysis_and_dashboard(self):
        self.register('a@x.com')
        self.login('a@x.com')
        r = self.client.post('/api/analyses/', FORM, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(r.data['report_id_code'].startswith('#ST-'))
        self.assertEqual(r.data['sector_label'], 'Lojistik & Tedarik')
        self.assertTrue(0 <= r.data['market_score'] <= 100)
        d = self.client.get('/api/dashboard/').data
        self.assertEqual(d['total_analyses'], 1)
        self.assertEqual(len(d['recent']), 1)

    def test_invalid_sector_rejected(self):
        self.register('a@x.com')
        self.login('a@x.com')
        r = self.client.post('/api/analyses/', {**FORM, 'sector': 'xx'},
                             format='json')
        self.assertEqual(r.status_code, 400)

    def test_cannot_write_reports_directly(self):
        self.register('a@x.com')
        self.login('a@x.com')
        r = self.client.post('/api/reports/', {'market_score': 100},
                             format='json')
        self.assertEqual(r.status_code, 405)

    def test_users_cannot_see_each_others_reports(self):
        self.register('a@x.com')
        self.login('a@x.com')
        rid = self.client.post('/api/analyses/', FORM, format='json').data['id']
        self.logout()
        self.register('b@x.com')
        self.login('b@x.com')
        self.assertEqual(self.client.get(f'/api/reports/{rid}/').status_code, 404)
        self.assertEqual(len(self.client.get('/api/reports/').data), 0)

    def test_export_json(self):
        self.register('a@x.com')
        self.login('a@x.com')
        rid = self.client.post('/api/analyses/', FORM, format='json').data['id']
        r = self.client.get(f'/api/reports/{rid}/export/?type=json')
        self.assertEqual(r.status_code, 200)
        self.assertIn('attachment', r['Content-Disposition'])
        self.assertEqual(
            self.client.get(f'/api/reports/{rid}/export/?type=pdf').status_code,
            501)


class InvestorTests(BaseCase):

    def setUp(self):
        super().setUp()
        self.register('ent@x.com')
        self.login('ent@x.com')
        self.rid = self.client.post(
            '/api/analyses/', FORM, format='json').data['id']
        self.logout()
        admin = User.objects.create_user('adm@x.com', 'adm@x.com', 'Sifre12345')
        set_role(admin, ROLE_ADMIN)
        self.register('inv@x.com', 'yatirimci')

    def test_unapproved_hidden_then_approved_visible_and_anonymous(self):
        self.login('inv@x.com')
        self.assertEqual(len(self.client.get('/api/investor/reports/').data), 0)
        self.logout()

        self.login('adm@x.com')
        r = self.client.post(f'/api/reports/{self.rid}/approve/')
        self.assertEqual(r.status_code, 200)
        self.logout()

        self.login('inv@x.com')
        items = self.client.get('/api/investor/reports/').data
        self.assertEqual(len(items), 1)
        self.assertNotIn('startup_name', items[0])
        self.assertNotIn('user', items[0])
        self.assertNotIn('startup', items[0])
        detail = self.client.get(f'/api/investor/reports/{self.rid}/').data
        self.assertIn('financial_forecast', detail)
        self.assertNotIn('startup_name', detail)
        self.assertEqual(
            len(self.client.get('/api/investor/reports/?q=lojistik').data), 1)
        self.assertEqual(
            len(self.client.get('/api/investor/reports/?q=zzzz').data), 0)

    def test_entrepreneur_cannot_use_investor_panel_or_approve(self):
        self.login('ent@x.com')
        self.assertEqual(self.client.get('/api/investor/reports/').status_code,
                         403)
        self.assertEqual(
            self.client.post(f'/api/reports/{self.rid}/approve/').status_code,
            403)
