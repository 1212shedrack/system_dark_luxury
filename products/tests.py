from decimal import Decimal
from io import BytesIO
import tempfile
from unittest.mock import MagicMock, patch
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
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

    def test_product_form_rejects_oversized_image_over_4mb(self):
        oversized = SimpleUploadedFile(
            'huge.jpg',
            b'x' * (4 * 1024 * 1024 + 1),
            content_type='image/jpeg',
        )
        form = ProductForm({
            'name': 'Huge Image Product',
            'category': 'Accessories',
            'quantity': '1',
            'price': '100',
        }, files={'image': oversized})
        self.assertFalse(form.is_valid())
        self.assertIn('image', form.errors)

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

    def test_product_form_preserves_category_name_on_edit(self):
        form = ProductForm(instance=self.product)
        self.assertEqual(form.initial['category'], 'Accessories')
        self.assertIn('value="Accessories"', str(form['category']))

    def test_sku_barcode_blank_null_uniqueness_and_cost_price_permission(self):
        cashier_form = ProductForm(include_cost_price=False)
        self.assertNotIn('cost_price', cashier_form.fields)

        p1_form = ProductForm({
            'name': 'Luxury Pen',
            'category': 'Stationery',
            'sku': '  PEN-01 ',
            'barcode': ' 12345678 ',
            'quantity': '10',
            'price': '25000',
            'cost_price': '15000',
        })
        self.assertTrue(p1_form.is_valid(), p1_form.errors)
        p1 = p1_form.save()
        self.assertEqual(p1.sku, 'PEN-01')
        self.assertEqual(p1.barcode, '12345678')
        self.assertEqual(p1.cost_price, Decimal('15000'))

        # Blank SKU and barcode normalize to None for multiple products
        p2_form = ProductForm({
            'name': 'Blank Code 1',
            'category': 'Stationery',
            'sku': '',
            'barcode': '   ',
            'quantity': '4',
            'price': '1000',
        })
        self.assertTrue(p2_form.is_valid(), p2_form.errors)
        p2 = p2_form.save()
        self.assertIsNone(p2.sku)
        self.assertIsNone(p2.barcode)

        # Duplicate SKU or barcode raises validation error
        dup_form = ProductForm({
            'name': 'Duplicate SKU Item',
            'category': 'Stationery',
            'sku': 'pen-01',
            'barcode': '12345678',
            'quantity': '2',
            'price': '500',
        })
        self.assertFalse(dup_form.is_valid())
        self.assertIn('sku', dup_form.errors)
        self.assertIn('barcode', dup_form.errors)

    def test_product_detail_permissions_and_cost_price_visibility(self):
        self.product.sku = 'CUFF-99'
        self.product.barcode = '99887766'
        self.product.cost_price = Decimal('9000.00')
        self.product.save()

        self.client.force_login(self.customer)
        cust_resp = self.client.get(reverse('product_detail', args=[self.product.pk]))
        self.assertEqual(cust_resp.status_code, 200)
        self.assertContains(cust_resp, 'Gold Cufflinks')
        self.assertContains(cust_resp, 'CUFF-99')
        self.assertNotContains(cust_resp, 'Cost Price (Admin)')

        self.client.force_login(self.admin)
        admin_resp = self.client.get(reverse('product_detail', args=[self.product.pk]))
        self.assertEqual(admin_resp.status_code, 200)
        self.assertContains(admin_resp, 'Cost Price (Admin)')
        self.assertContains(admin_resp, '9000')

        self.product.is_active = False
        self.product.save(update_fields=['is_active'])
        self.client.force_login(self.customer)
        self.assertEqual(
            self.client.get(reverse('product_detail', args=[self.product.pk])).status_code,
            404,
        )
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get(reverse('product_detail', args=[self.product.pk])).status_code,
            200,
        )

    def test_manage_products_filters_and_csv_export(self):
        self.product.sku = 'GF-100'
        self.product.save(update_fields=['sku'])
        out_prod = Product.objects.create(
            name='Silk Scarf',
            category=self.category,
            quantity=Decimal('0'),
            price=Decimal('8000.00'),
            sku='SC-000',
            is_active=True,
        )
        self.client.force_login(self.admin)

        search_resp = self.client.get(reverse('manage_products'), {'q': 'GF-100'})
        self.assertEqual(search_resp.status_code, 200)
        self.assertContains(search_resp, 'Gold Cufflinks')
        self.assertNotContains(search_resp, 'Silk Scarf')

        stock_resp = self.client.get(reverse('manage_products'), {'stock': 'out'})
        self.assertEqual(stock_resp.status_code, 200)
        self.assertContains(stock_resp, out_prod.name)
        self.assertNotContains(stock_resp, 'Gold Cufflinks')

        csv_resp = self.client.get(reverse('export_products_csv'))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('text/csv', csv_resp['Content-Type'])
        self.assertIn('Gold Cufflinks', csv_resp.content.decode('utf-8'))

    def test_product_image_upload_display_and_replacement_workflow(self):
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(
                MEDIA_ROOT=tmp_media,
                STORAGES={
                    'default': {
                        'BACKEND': 'django.core.files.storage.FileSystemStorage',
                        'OPTIONS': {'location': tmp_media, 'base_url': '/media/'},
                    },
                    'staticfiles': {
                        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
                    },
                },
            ):
                png_buf = BytesIO()
                Image.new('RGB', (12, 12), (212, 169, 74)).save(png_buf, format='PNG')
                uploaded = SimpleUploadedFile(
                    'luxury_watch.png',
                    png_buf.getvalue(),
                    content_type='image/png',
                )

                self.client.force_login(self.admin)
                create_resp = self.client.post(
                    reverse('add_product') + '?next=manage',
                    {
                        'name': 'Obsidian Watch',
                        'category': 'Watches',
                        'sku': 'OBS-1',
                        'quantity': '6',
                        'unit': 'piece',
                        'price': '45000',
                        'cost_price': '30000',
                        'status_fields_present': '1',
                        'is_active': 'on',
                        'image': uploaded,
                    },
                )
                self.assertRedirects(create_resp, reverse('manage_products'))

                created = Product.objects.get(name='Obsidian Watch')
                self.assertTrue(bool(created.image))
                original_image_name = created.image.name

                list_resp = self.client.get(reverse('product_list'))
                self.assertContains(list_resp, created.image.url)
                detail_resp = self.client.get(reverse('product_detail', args=[created.pk]))
                self.assertContains(detail_resp, created.image.url)

                # Updating price without uploading a new image preserves original image
                upd_resp = self.client.post(
                    reverse('update_product', args=[created.pk]),
                    {
                        'name': 'Obsidian Watch',
                        'category': 'Watches',
                        'sku': 'OBS-1',
                        'quantity': '6',
                        'unit': 'piece',
                        'price': '47000',
                        'cost_price': '30000',
                        'status_fields_present': '1',
                        'is_active': 'on',
                    },
                )
                self.assertRedirects(upd_resp, reverse('manage_products'))
                created.refresh_from_db()
                self.assertEqual(created.image.name, original_image_name)

                # Clean up file before TemporaryDirectory exits on Windows
                created.image.delete(save=False)
