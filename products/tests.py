from decimal import Decimal
from unittest.mock import MagicMock, patch
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from POS.models import Sale, SaleItem
from .models import Category, Product
from .signals import delete_image_on_product_delete, delete_old_image_on_product_update

User = get_user_model()


class ProductsPhase0Tests(TestCase):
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
            staff_number='3001',
        )
        self.customer = User.objects.create_user(
            username='customer1',
            email='customer1@example.com',
            password='Password123!',
            role='customer',
        )
        self.category = Category.objects.create(name='Accessories')
        self.product = Product.objects.create(
            name='Gold Cufflinks',
            category=self.category,
            quantity=Decimal('5.000'),
            price=Decimal('15000.00'),
            is_active=True,
        )

    def test_default_product_image_static_asset_exists(self):
        self.assertIsNotNone(finders.find('products/img/default.jpg'))

    def test_anonymous_cannot_access_product_crud(self):
        for url in [
            reverse('manage_products'),
            reverse('add_product'),
            reverse('update_product', args=[self.product.pk]),
            reverse('delete_product', args=[self.product.pk]),
        ]:
            resp = self.client.get(url)
            self.assertRedirects(resp, reverse('login'), fetch_redirect_response=False)

    def test_customer_forbidden_from_product_crud(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('manage_products')).status_code, 403)
        self.assertEqual(self.client.get(reverse('add_product')).status_code, 403)
        self.assertEqual(
            self.client.get(reverse('update_product', args=[self.product.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse('delete_product', args=[self.product.pk])).status_code,
            403,
        )

    def test_cashier_can_add_product_but_not_manage_update_delete(self):
        self.client.force_login(self.cashier)
        self.assertEqual(self.client.get(reverse('add_product')).status_code, 200)
        self.assertEqual(self.client.get(reverse('manage_products')).status_code, 403)
        self.assertEqual(
            self.client.get(reverse('update_product', args=[self.product.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse('delete_product', args=[self.product.pk])).status_code,
            403,
        )

    def test_delete_product_requires_post_and_deactivates_if_sold(self):
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get(reverse('delete_product', args=[self.product.pk])).status_code,
            405,
        )

        sale = Sale.objects.create(cashier=self.cashier, total_amount=Decimal('15000.00'))
        SaleItem.objects.create(
            sale=sale,
            product=self.product,
            quantity=1,
            unit_price=self.product.price,
        )

        resp = self.client.post(reverse('delete_product', args=[self.product.pk]))
        self.assertRedirects(resp, reverse('manage_products'))
        self.product.refresh_from_db()
        self.assertFalse(self.product.is_active)

    def test_product_image_signals_use_storage_delete_without_path(self):
        fake_image = MagicMock()
        delete_image_on_product_delete(Product, MagicMock(image=fake_image))
        fake_image.delete.assert_called_once_with(save=False)

        self.product.image = 'products/old_watch.png'
        self.product.save(update_fields=['image'])
        updated = Product(
            pk=self.product.pk,
            name=self.product.name,
            price=self.product.price,
            image='products/new_watch.png',
        )
        with patch('django.db.models.fields.files.ImageFieldFile.delete') as mock_delete:
            delete_old_image_on_product_update(Product, updated)
            mock_delete.assert_called_once_with(save=False)
