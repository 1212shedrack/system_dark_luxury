from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from products.models import Category, Product
from .models import Cart, CartItem

User = get_user_model()


class CartPhase0Tests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username='cust1',
            email='cust1@example.com',
            password='Password123!',
            role='customer',
        )
        self.category = Category.objects.create(name='Timepieces')
        self.product = Product.objects.create(
            name='Chronograph',
            category=self.category,
            quantity=Decimal('5.000'),
            price=Decimal('12000.00'),
            is_active=True,
        )

    def test_cart_add_redirects_safely_without_referer(self):
        resp = self.client.get(reverse('cart:cart_add', args=[self.product.id]))
        self.assertRedirects(resp, reverse('product_list'))

    def test_cart_remove_and_update_require_post(self):
        self.client.get(reverse('cart:cart_add', args=[self.product.id]))

        self.assertEqual(
            self.client.get(reverse('cart:cart_remove', args=[self.product.id])).status_code,
            405,
        )
        self.assertEqual(
            self.client.get(reverse('cart:cart_update', args=[self.product.id])).status_code,
            405,
        )

        resp = self.client.post(
            reverse('cart:cart_update', args=[self.product.id]),
            {'quantity': '3'},
        )
        self.assertRedirects(resp, reverse('cart:cart_detail'))
        self.assertEqual(self.client.session['cart'][str(self.product.id)]['quantity'], 3)

        # Updating to <= 0 removes item
        self.client.post(
            reverse('cart:cart_update', args=[self.product.id]),
            {'quantity': '0'},
        )
        self.assertNotIn(str(self.product.id), self.client.session.get('cart', {}))

    def test_login_syncs_session_cart_to_db_without_clearing_session_cart(self):
        self.client.get(reverse('cart:cart_add', args=[self.product.id]))
        self.client.post(
            reverse('login'),
            {'identifier': 'cust1', 'password': 'Password123!'},
        )
        db_cart = Cart.objects.get(user=self.customer)
        self.assertEqual(CartItem.objects.get(cart=db_cart, product=self.product).quantity, 1)
        self.assertIn(str(self.product.id), self.client.session.get('cart', {}))
