import re
from decimal import Decimal
from unittest.mock import patch
import dj_database_url
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from orders.models import Order, OrderItem
from products.models import Category, Product

User = get_user_model()


class AccountsPhase0Tests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin1',
            email='admin1@example.com',
            password='Password123!',
            role='admin',
        )
        self.cashier = User.objects.create_user(
            username='cashier1',
            email='cashier1@example.com',
            password='Password123!',
            role='cashier',
            staff_number='5001',
        )
        self.customer = User.objects.create_user(
            username='customer1',
            email='customer1@example.com',
            password='Password123!',
            role='customer',
        )

    def test_dashboards_enforce_role_permissions(self):
        self.assertRedirects(
            self.client.get(reverse('admin_dashboard')),
            reverse('login'),
            fetch_redirect_response=False,
        )
        self.assertRedirects(
            self.client.get(reverse('cashier_dashboard')),
            reverse('login'),
            fetch_redirect_response=False,
        )

        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('cashier_dashboard')).status_code, 403)

        self.client.force_login(self.cashier)
        self.assertEqual(self.client.get(reverse('admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('cashier_dashboard')).status_code, 200)

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('admin_dashboard')).status_code, 200)

    def test_admin_dashboard_and_customer_detail_multiply_order_quantity(self):
        cat = Category.objects.create(name='Watches')
        prod = Product.objects.create(
            name='Watch',
            category=cat,
            quantity=Decimal('10.000'),
            price=Decimal('1500.00'),
        )
        order = Order.objects.create(customer=self.customer, status='completed')
        OrderItem.objects.create(
            order=order,
            product=prod,
            quantity=3,
            price=Decimal('1500.00'),
        )

        self.client.force_login(self.admin)
        dash_resp = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(Decimal(dash_resp.context['today_orders_rev']), Decimal('4500.00'))

        detail_resp = self.client.get(reverse('customer_detail', args=[self.customer.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertEqual(Decimal(detail_resp.context['total_spent']), Decimal('4500.00'))

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_forgot_and_reset_password_flow(self):
        get_resp = self.client.get(reverse('forgot_password'))
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'name="identifier"')

        post_resp = self.client.post(
            reverse('forgot_password'),
            {'identifier': self.customer.username},
        )
        self.assertEqual(post_resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

        match = re.search(r'/reset-password/([^/]+)/([^/]+)/', mail.outbox[0].body)
        self.assertIsNotNone(match)
        uidb64, token = match.groups()

        reset_url = reverse('reset_password', kwargs={'uidb64': uidb64, 'token': token})
        reset_get = self.client.get(reset_url)
        self.assertEqual(reset_get.status_code, 200)
        self.assertContains(reset_get, 'name="password1"')

        reset_post = self.client.post(
            reset_url,
            {'password1': 'NewStrongPass99!', 'password2': 'NewStrongPass99!'},
        )
        self.assertEqual(reset_post.status_code, 200)
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.check_password('NewStrongPass99!'))

    def test_invalid_reset_token_shows_error(self):
        resp = self.client.get(
            reverse('reset_password', kwargs={'uidb64': 'invalid', 'token': 'bad-token'})
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context['invalid'])

    @patch('accounts.views.send_mail', side_effect=ConnectionRefusedError('SMTP refused'))
    def test_forgot_password_handles_mail_connection_error_gracefully(self, mock_send):
        resp = self.client.post(
            reverse('forgot_password'),
            {'identifier': self.customer.username},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIsNotNone(resp.context['error'])
        self.assertIsNone(resp.context['message'])
        mock_send.assert_called_once()

    def test_local_default_database_is_sqlite_and_postgres_url_parses(self):
        self.assertEqual(settings.DATABASES['default']['ENGINE'], 'django.db.backends.sqlite3')
        pg_cfg = dj_database_url.parse(
            'postgresql://postgres.ref:secret@aws-0-eu-west-1.pooler.supabase.com:5432/postgres',
            conn_max_age=60,
            conn_health_checks=True,
            ssl_require=True,
        )
        self.assertEqual(pg_cfg['ENGINE'], 'django.db.backends.postgresql')
        self.assertEqual(pg_cfg['PORT'], 5432)
        self.assertEqual(pg_cfg['OPTIONS']['sslmode'], 'require')

    def test_wsgi_exposes_vercel_app_callable(self):
        from ecomm.wsgi import app, application
        self.assertIs(app, application)

    def test_vercel_host_allowed_in_settings(self):
        self.assertIn('.vercel.app', settings.ALLOWED_HOSTS)
        self.assertIn('https://*.vercel.app', settings.CSRF_TRUSTED_ORIGINS)
