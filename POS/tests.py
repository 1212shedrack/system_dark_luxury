import json
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.models import StockMovement
from products.models import Category, Product
from .models import Sale

User = get_user_model()


class POSPhase0Tests(TestCase):
    def setUp(self):
        self.cashier = User.objects.create_user(
            username='cashier1',
            email='cashier1@example.com',
            password='Password123!',
            role='cashier',
            staff_number='1001',
        )
        self.customer = User.objects.create_user(
            username='customer1',
            email='customer1@example.com',
            password='Password123!',
            role='customer',
        )
        self.category = Category.objects.create(name='Watches')
        self.product = Product.objects.create(
            name='Luxury Watch',
            category=self.category,
            quantity=Decimal('10.000'),
            price=Decimal('5000.00'),
            is_active=True,
        )

    def test_unauthenticated_redirects_to_login_without_no_reverse_match(self):
        response = self.client.get(reverse('pos:screen'))
        self.assertRedirects(response, reverse('login'), fetch_redirect_response=False)

    def test_customer_cannot_access_pos(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse('pos:screen'))
        self.assertEqual(response.status_code, 403)

    def test_process_sale_rejects_invalid_payment_method(self):
        self.client.force_login(self.cashier)
        response = self.client.post(
            reverse('pos:process'),
            data=json.dumps({
                'items': [{'product_id': self.product.id, 'quantity': 1}],
                'payment_method': 'crypto',
                'amount_paid': 5000,
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Sale.objects.count(), 0)

    def test_process_sale_rejects_underpayment_and_rolls_back(self):
        self.client.force_login(self.cashier)
        response = self.client.post(
            reverse('pos:process'),
            data=json.dumps({
                'items': [{'product_id': self.product.id, 'quantity': 2}],
                'payment_method': 'cash',
                'amount_paid': 5000,
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Sale.objects.count(), 0)
        self.assertEqual(StockMovement.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal('10.000'))

    def test_process_sale_success_deducts_stock_and_logs_movement(self):
        self.client.force_login(self.cashier)
        response = self.client.post(
            reverse('pos:process'),
            data=json.dumps({
                'items': [{'product_id': self.product.id, 'quantity': 2}],
                'payment_method': 'cash',
                'amount_paid': 12000,
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(Decimal(data['total']), Decimal('10000.00'))
        self.assertEqual(Decimal(data['change']), Decimal('2000.00'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal('8.000'))
        self.assertEqual(StockMovement.objects.filter(movement_type='sale').count(), 1)

    def test_fractional_sale_respects_allow_decimal(self):
        self.client.force_login(self.cashier)
        # Integer-only product rejects 1.5
        resp_reject = self.client.post(
            reverse('pos:process'),
            data=json.dumps({
                'items': [{'product_id': self.product.id, 'quantity': '1.5'}],
                'payment_method': 'cash',
                'amount_paid': 10000,
            }),
            content_type='application/json',
        )
        self.assertEqual(resp_reject.status_code, 400)

        # Decimal-enabled product accepts 1.5
        sugar = Product.objects.create(
            name='Sugar',
            category=self.category,
            quantity=Decimal('10.000'),
            unit='kg',
            allow_decimal=True,
            price=Decimal('2000.00'),
            is_active=True,
        )
        resp_ok = self.client.post(
            reverse('pos:process'),
            data=json.dumps({
                'items': [{'product_id': sugar.id, 'quantity': '1.5'}],
                'payment_method': 'cash',
                'amount_paid': 5000,
            }),
            content_type='application/json',
        )
        self.assertEqual(resp_ok.status_code, 200)
        sugar.refresh_from_db()
        self.assertEqual(sugar.quantity, Decimal('8.500'))
        movement = StockMovement.objects.get(product=sugar)
        self.assertEqual(movement.quantity, Decimal('-1.500'))

    def test_sale_number_avoids_collision_after_deletion(self):
        s1 = Sale.objects.create(cashier=self.cashier, total_amount=Decimal('1000.00'))
        s2 = Sale.objects.create(cashier=self.cashier, total_amount=Decimal('1000.00'))
        s1.delete()
        s3 = Sale.objects.create(cashier=self.cashier, total_amount=Decimal('1000.00'))
        self.assertNotEqual(s2.sale_number, s3.sale_number)
        self.assertTrue(s3.sale_number.endswith('-0003'))
