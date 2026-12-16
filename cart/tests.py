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

    def test_cart_links_to_product_detail_and_preserves_cart_state(self):
        self.client.get(reverse('cart:cart_add', args=[self.product.id]))
        self.client.post(
            reverse('cart:cart_update', args=[self.product.id]),
            {'quantity': '2'},
        )

        detail_url = reverse('product_detail', args=[self.product.id])
        cart_resp = self.client.get(reverse('cart:cart_detail'))
        self.assertEqual(cart_resp.status_code, 200)
        self.assertContains(cart_resp, f'{detail_url}?from=cart')

        prod_resp = self.client.get(detail_url, {'from': 'cart'})
        self.assertEqual(prod_resp.status_code, 200)
        self.assertContains(prod_resp, reverse('cart:cart_detail'))
        # Cart state and quantity remain unchanged after opening product details
        self.assertEqual(self.client.session['cart'][str(self.product.id)]['quantity'], 2)

    def test_cart_handles_out_of_stock_and_deleted_product_safely(self):
        empty_prod = Product.objects.create(
            name='Empty Stock',
            category=self.category,
            quantity=Decimal('0'),
            price=Decimal('5000.00'),
            is_active=True,
        )
        self.client.get(reverse('cart:cart_add', args=[empty_prod.id]))
        self.assertNotIn(str(empty_prod.id), self.client.session.get('cart', {}))

        self.client.get(reverse('cart:cart_add', args=[self.product.id]))
        self.product.delete()
        resp = self.client.get(reverse('cart:cart_detail'))
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn(str(self.product.id), self.client.session.get('cart', {}))
