from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from orders.models import Order, OrderItem
from products.models import Category, Product
from .models import StockMovement

User = get_user_model()


class InventoryPhase0Tests(TestCase):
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
            staff_number='2001',
        )
        self.customer = User.objects.create_user(
            username='customer1',
            email='customer1@example.com',
            password='Password123!',
            role='customer',
        )
        self.category = Category.objects.create(name='Fragrances')
        self.product = Product.objects.create(
            name='Oud Elixir',
            category=self.category,
            quantity=Decimal('10.000'),
            price=Decimal('25000.00'),
            is_active=True,
        )

    def test_inventory_requires_admin(self):
        self.assertRedirects(
            self.client.get(reverse('inventory:overview')),
            reverse('login'),
            fetch_redirect_response=False,
        )
        for user in (self.customer, self.cashier):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse('inventory:overview')).status_code, 403)
            self.assertEqual(self.client.get(reverse('inventory:log')).status_code, 403)
            self.assertEqual(
                self.client.post(
                    reverse('inventory:restock', args=[self.product.pk]),
                    {'quantity': 5},
                ).status_code,
                403,
            )

    def test_admin_can_restock_via_post_only(self):
        self.client.force_login(self.admin)
        get_resp = self.client.get(reverse('inventory:restock', args=[self.product.pk]))
        self.assertEqual(get_resp.status_code, 405)

        post_resp = self.client.post(
            reverse('inventory:restock', args=[self.product.pk]),
            {'quantity': '5', 'note': 'Morning delivery'},
        )
        self.assertRedirects(post_resp, reverse('inventory:overview'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal('15.000'))
        self.assertEqual(StockMovement.objects.filter(movement_type='restock').count(), 1)

    def test_cancelling_pending_order_does_not_inflate_stock(self):
        order = Order.objects.create(customer=self.customer, status='pending')
        OrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=3,
            price=self.product.price,
        )
        order.status = 'cancelled'
        order.save()

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal('10.000'))
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_cancelling_confirmed_order_restores_stock_once(self):
        order = Order.objects.create(customer=self.customer, status='pending')
        OrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=3,
            price=self.product.price,
        )
        order.status = 'confirmed'
        order.save()

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal('7.000'))
        self.assertEqual(StockMovement.objects.filter(movement_type='order').count(), 1)

        order.status = 'cancelled'
        order.save()
        order.save()  # second save must not double-restore

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal('10.000'))
        self.assertEqual(StockMovement.objects.filter(movement_type='refund').count(), 1)

    def test_decimal_restock_respects_allow_decimal(self):
        self.client.force_login(self.admin)
        self.client.post(
            reverse('inventory:restock', args=[self.product.pk]),
            {'quantity': '1.5'},
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal('10.000'))

        bulk = Product.objects.create(
            name='Rice',
            category=self.category,
            quantity=Decimal('5.000'),
            unit='kg',
            allow_decimal=True,
            price=Decimal('3000.00'),
        )
        self.client.post(
            reverse('inventory:restock', args=[bulk.pk]),
            {'quantity': '2.5'},
        )
        bulk.refresh_from_db()
        self.assertEqual(bulk.quantity, Decimal('7.500'))

    def test_restock_with_purchase_cost_updates_weighted_average_cost(self):
        from products.models import ProductUnit
        from .models import StockPurchase

        sugar = Product.objects.create(
            name='Sugar WAC',
            category=self.category,
            quantity=Decimal('50.000'),
            unit='kg',
            allow_decimal=True,
            price=Decimal('3500.00'),
            cost_price=Decimal('3000.0000'),
        )
        u_500 = ProductUnit.objects.create(
            product=sugar, name='500 g', conversion_factor=Decimal('0.5')
        )
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse('inventory:restock', args=[sugar.pk]),
            {
                'quantity': '50',
                'purchase_unit': 'Sack',
                'conversion_factor': '1',
                'total_cost': '170000',
                'note': 'Batch 2',
            },
        )
        self.assertRedirects(resp, reverse('inventory:overview'))
        sugar.refresh_from_db()
        self.assertEqual(sugar.quantity, Decimal('100.000'))
        self.assertEqual(sugar.cost_price, Decimal('3200.0000'))

        u_500.refresh_from_db()
        self.assertEqual(u_500.effective_buying_cost, Decimal('1600.00'))
        self.assertEqual(u_500.expected_profit, Decimal('150.00'))
        self.assertEqual(StockPurchase.objects.filter(product=sugar).count(), 1)
