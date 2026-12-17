import json
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.models import StockMovement
from products.models import Category, Product, ProductUnit
from .models import Sale, SaleItem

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


class POSUnitPricingAndCostingTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin_pos',
            email='admin_pos@example.com',
            password='Password123!',
            role='admin',
        )
        self.cashier = User.objects.create_user(
            username='cashier_pos',
            email='cashier_pos@example.com',
            password='Password123!',
            role='cashier',
            staff_number='6001',
        )
        self.category = Category.objects.create(name='Groceries')
        self.sugar = Product.objects.create(
            name='Sugar',
            category=self.category,
            quantity=Decimal('50.000'),
            unit='kg',
            allow_decimal=True,
            price=Decimal('3500.00'),
            cost_price=Decimal('3000.0000'),
            is_active=True,
        )
        self.u_1kg = ProductUnit.objects.create(
            product=self.sugar, name='1 kg', conversion_factor=Decimal('1'), is_default=True
        )
        self.u_250g = ProductUnit.objects.create(
            product=self.sugar, name='250 g', conversion_factor=Decimal('0.25')
        )

    def test_sell_250g_and_two_250g_deducts_stock_and_records_profit(self):
        self.client.force_login(self.cashier)

        # 1) Sell 1 x 250 g (TSh 875, deducts 0.250 kg, cost 750, profit 125)
        r1 = self.client.post(
            reverse('pos:process'),
            data=json.dumps({
                'items': [{
                    'product_id': self.sugar.id,
                    'quantity': 1,
                    'selling_unit_id': self.u_250g.id,
                }],
                'payment_method': 'mobile_money',
                'amount_paid': 875,
            }),
            content_type='application/json',
        )
        self.assertEqual(r1.status_code, 200)
        d1 = r1.json()
        self.assertEqual(Decimal(d1['total']), Decimal('875.00'))
        self.sugar.refresh_from_db()
        self.assertEqual(self.sugar.quantity, Decimal('49.750'))

        sale1 = Sale.objects.get(pk=d1['sale_id'])
        self.assertEqual(sale1.total_cost, Decimal('750.00'))
        self.assertEqual(sale1.gross_profit, Decimal('125.00'))

        # 2) Sell 2 x 250 g (TSh 1750, deducts 0.500 kg, cost 1500, profit 250)
        r2 = self.client.post(
            reverse('pos:process'),
            data=json.dumps({
                'items': [{
                    'product_id': self.sugar.id,
                    'quantity': 2,
                    'selling_unit_id': self.u_250g.id,
                }],
                'payment_method': 'card',
                'amount_paid': 1750,
            }),
            content_type='application/json',
        )
        self.assertEqual(r2.status_code, 200)
        d2 = r2.json()
        self.assertEqual(Decimal(d2['total']), Decimal('1750.00'))
        self.sugar.refresh_from_db()
        self.assertEqual(self.sugar.quantity, Decimal('49.250'))

        sale2 = Sale.objects.get(pk=d2['sale_id'])
        item2 = sale2.items.get()
        self.assertEqual(item2.unit_name, '250 g')
        self.assertEqual(item2.quantity, Decimal('2.000'))
        self.assertEqual(item2.base_quantity, Decimal('0.500'))
        self.assertEqual(item2.unit_price, Decimal('875.00'))
        self.assertEqual(item2.unit_cost, Decimal('750.0000'))
        self.assertEqual(item2.base_unit_cost, Decimal('3000.0000'))
        self.assertEqual(item2.total_cost, Decimal('1500.00'))
        self.assertEqual(item2.gross_profit, Decimal('250.00'))

        mv2 = StockMovement.objects.get(reference=sale2.sale_number, movement_type='sale')
        self.assertEqual(mv2.quantity, Decimal('-0.500'))

        # Receipt renders unit and total cleanly
        receipt_resp = self.client.get(reverse('pos:receipt', args=[sale2.id]))
        self.assertEqual(receipt_resp.status_code, 200)
        self.assertContains(receipt_resp, '250 g')
        self.assertContains(receipt_resp, '1750')

        # Refund restores converted base quantity (0.500 kg), not 2 kg
        refund_resp = self.client.post(reverse('pos:refund', args=[sale2.id]))
        self.assertRedirects(refund_resp, reverse('pos:history'))
        self.sugar.refresh_from_db()
        self.assertEqual(self.sugar.quantity, Decimal('49.750'))

    def test_historical_sale_snapshots_preserved_when_new_purchase_changes_wac(self):
        from inventory.services import record_purchase

        self.client.force_login(self.cashier)
        # Sale 1 at cost_price = 3000/kg
        r1 = self.client.post(
            reverse('pos:process'),
            data=json.dumps({
                'items': [{
                    'product_id': self.sugar.id,
                    'quantity': 2,
                    'selling_unit_id': self.u_250g.id,
                }],
                'payment_method': 'cash',
                'amount_paid': 2000,
            }),
            content_type='application/json',
        )
        self.assertEqual(r1.status_code, 200)
        sale1_id = r1.json()['sale_id']
        self.sugar.refresh_from_db()
        self.assertEqual(self.sugar.quantity, Decimal('49.500'))

        # New purchase at higher cost: 50.5 kg for 171,700 -> 3400/kg
        # Existing value = 49.5 * 3000 = 148,500; Total = 320,200 / 100 kg = 3,202/kg
        record_purchase(
            product=self.sugar,
            purchase_quantity=Decimal('50.5'),
            purchase_unit='kg',
            conversion_factor=Decimal('1'),
            total_cost=Decimal('171700'),
            user=self.admin,
        )
        self.sugar.refresh_from_db()
        self.assertEqual(self.sugar.quantity, Decimal('100.000'))
        self.assertEqual(self.sugar.cost_price, Decimal('3202.0000'))

        # Unit buying cost updated automatically
        self.u_250g.refresh_from_db()
        self.assertEqual(self.u_250g.effective_buying_cost, Decimal('800.50'))

        # Historical Sale 1 snapshot remains untouched (3000/kg, cost 1500, profit 250)
        s1_item = SaleItem.objects.get(sale_id=sale1_id)
        self.assertEqual(s1_item.base_unit_cost, Decimal('3000.0000'))
        self.assertEqual(s1_item.total_cost, Decimal('1500.00'))
        self.assertEqual(s1_item.gross_profit, Decimal('250.00'))

        # New Sale 2 uses updated WAC 3202/kg (250g cost = 800.50, 2x = 1601.00, profit = 149.00)
        r2 = self.client.post(
            reverse('pos:process'),
            data=json.dumps({
                'items': [{
                    'product_id': self.sugar.id,
                    'quantity': 2,
                    'selling_unit_id': self.u_250g.id,
                }],
                'payment_method': 'cash',
                'amount_paid': 2000,
            }),
            content_type='application/json',
        )
        self.assertEqual(r2.status_code, 200)
        sale2 = Sale.objects.get(pk=r2.json()['sale_id'])
        self.assertEqual(sale2.total_cost, Decimal('1601.00'))
        self.assertEqual(sale2.gross_profit, Decimal('149.00'))

    def test_pos_screen_and_search_return_units_and_support_legacy_products(self):
        legacy = Product.objects.create(
            name='Legacy Cufflinks',
            category=self.category,
            quantity=Decimal('5.000'),
            unit='piece',
            price=Decimal('15000.00'),
            is_active=True,
        )
        self.client.force_login(self.cashier)
        screen_resp = self.client.get(reverse('pos:screen'))
        self.assertEqual(screen_resp.status_code, 200)
        self.assertContains(screen_resp, 'pos-products-data')
        self.assertContains(screen_resp, '250 g')

        search_resp = self.client.get(reverse('pos:api_search'), {'q': 'Sugar'})
        self.assertEqual(search_resp.status_code, 200)
        results = search_resp.json()['results']
        self.assertEqual(len(results[0]['units']), 2)

        # Legacy product without ProductUnit sells cleanly
        legacy_sale = self.client.post(
            reverse('pos:process'),
            data=json.dumps({
                'items': [{'product_id': legacy.id, 'quantity': 2}],
                'payment_method': 'cash',
                'amount_paid': 30000,
            }),
            content_type='application/json',
        )
        self.assertEqual(legacy_sale.status_code, 200)
        legacy.refresh_from_db()
        self.assertEqual(legacy.quantity, Decimal('3.000'))
