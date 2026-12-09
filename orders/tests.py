from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import ProtectedError
from django.test import TestCase

from products.models import Category, Product
from .models import Order, OrderItem

User = get_user_model()


class OrdersPhase1Tests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username='cust_ord',
            email='cust_ord@example.com',
            password='Password123!',
            role='customer',
        )
        self.category = Category.objects.create(name='Spices')
        self.product = Product.objects.create(
            name='Saffron',
            category=self.category,
            quantity=Decimal('10.000'),
            unit='g',
            allow_decimal=True,
            price=Decimal('1000.00'),
        )

    def test_order_item_protects_product_and_supports_decimal_quantity(self):
        order = Order.objects.create(customer=self.customer, status='pending')
        item = OrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=Decimal('2.500'),
            price=self.product.price,
        )
        self.assertEqual(item.total_price(), Decimal('2500.00000'))
        with self.assertRaises(ProtectedError):
            self.product.delete()
