from decimal import Decimal
from io import BytesIO
from unittest.mock import MagicMock, patch
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from POS.models import Sale, SaleItem
from .models import Category, Product
from .forms import ProductForm
from .signals import (
    delete_image_on_product_delete,
    delete_old_image_on_product_update,
    delete_replaced_image_after_save,
)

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

    def test_product_without_image_remains_blank(self):
        self.assertFalse(self.product.image)

    def test_product_form_rejects_invalid_image_type(self):
        invalid_image = SimpleUploadedFile(
            'product.txt',
            b'not an image',
            content_type='text/plain',
        )
        form = ProductForm({
            'name': 'Invalid Image Product',
            'category': 'Accessories',
            'quantity': '1',
            'price': '100',
            'description': '',
        }, files={'image': invalid_image})
        self.assertFalse(form.is_valid())
        self.assertIn('image', form.errors)

    def test_product_form_accepts_valid_image_and_no_image(self):
        png_buffer = BytesIO()
        Image.new('RGB', (1, 1), (255, 255, 255)).save(
            png_buffer,
            format='PNG',
        )
        image = SimpleUploadedFile(
            'product.png',
            png_buffer.getvalue(),
            content_type='image/png',
        )
        form = ProductForm({
            'name': 'Valid Image Product',
            'category': 'Accessories',
            'quantity': '1',
            'price': '100',
            'description': '',
        }, files={'image': image})
        self.assertTrue(form.is_valid(), form.errors)

        no_image_form = ProductForm({
            'name': 'No Image Product',
            'category': 'Accessories',
            'quantity': '1',
            'price': '100',
            'description': '',
        })
        self.assertTrue(no_image_form.is_valid(), no_image_form.errors)

    def test_create_product_without_image_and_update_without_replacement(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('add_product'), {
            'name': 'Blank Image Product',
            'category': 'Accessories',
            'quantity': '2',
            'price': '500',
            'description': '',
        })
        self.assertRedirects(response, reverse('product_list'))
        created = Product.objects.get(name='Blank Image Product')
        self.assertFalse(created.image)

        self.product.image = 'products/existing.png'
        self.product.save(update_fields=['image'])
        response = self.client.post(
            reverse('update_product', args=[self.product.pk]),
            {
                'name': self.product.name,
                'category': 'Accessories',
                'quantity': '5',
                'price': '15000',
                'description': '',
            },
        )
        self.assertRedirects(response, reverse('manage_products'))
        self.product.refresh_from_db()
        self.assertEqual(str(self.product.image), 'products/existing.png')

    @patch('products.views.ProductForm.save', side_effect=OSError('storage unavailable'))
    def test_storage_save_error_is_displayed_instead_of_silent_failure(self, mock_save):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('add_product'), {
            'name': 'Storage Error Product',
            'category': 'Accessories',
            'quantity': '1',
            'price': '500',
            'description': '',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'The image could not be uploaded.',
        )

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
        delete_old_image_on_product_update(Product, updated)
        old_image = updated._old_product_image
        with patch.object(old_image, 'delete') as mock_delete:
            delete_replaced_image_after_save(Product, updated)
            mock_delete.assert_called_once_with(save=False)
