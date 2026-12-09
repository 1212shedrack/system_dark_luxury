from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from orders.models import Order, OrderItem
from POS.models import Sale, SaleItem
from products.models import Category, Product

User = get_user_model()


class ReportsPhase0Tests(TestCase):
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
            staff_number='4001',
        )
        self.customer = User.objects.create_user(
            username='customer1',
            email='customer1@example.com',
            password='Password123!',
            role='customer',
        )
        self.category = Category.objects.create(name='Leather')
        self.product = Product.objects.create(
            name='Leather Bag',
            category=self.category,
            quantity=Decimal('4.000'),
            price=Decimal('1000.00'),
            is_active=True,
        )

        # Order with quantity=3 -> revenue must be 3000.00, not 1000.00
        self.order = Order.objects.create(customer=self.customer, status='completed')
        OrderItem.objects.create(
            order=self.order,
            product=self.product,
            quantity=3,
            price=Decimal('1000.00'),
        )

        # POS Sale with quantity=2 -> revenue 2000.00
        self.sale = Sale.objects.create(
            cashier=self.cashier,
            total_amount=Decimal('2000.00'),
            amount_paid=Decimal('2000.00'),
            status=Sale.STATUS_COMPLETED,
        )
        SaleItem.objects.create(
            sale=self.sale,
            product=self.product,
            quantity=2,
            unit_price=Decimal('1000.00'),
        )

    def test_reports_and_export_require_admin(self):
        self.assertRedirects(
            self.client.get(reverse('reports:overview')),
            reverse('login'),
            fetch_redirect_response=False,
        )
        for user in (self.customer, self.cashier):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse('reports:overview')).status_code, 403)
            self.assertEqual(self.client.get(reverse('reports:export')).status_code, 403)

    def test_report_overview_calculates_quantity_weighted_revenue_and_stock_value(self):
        self.client.force_login(self.admin)
        resp = self.client.get(reverse('reports:overview') + '?period=today')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Decimal(resp.context['orders_revenue']), Decimal('3000.00'))
        self.assertEqual(resp.context['total_revenue'], 5000.0)
        self.assertEqual(Decimal(resp.context['total_stock_value']), Decimal('4000.000'))
        top_products = list(resp.context['top_products'])
        self.assertEqual(top_products[0]['total_revenue'], Decimal('2000.00'))

    def test_admin_can_export_csv(self):
        self.client.force_login(self.admin)
        resp = self.client.get(reverse('reports:export') + '?period=today')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'text/csv')
        self.assertIn(self.sale.sale_number, resp.content.decode('utf-8'))
