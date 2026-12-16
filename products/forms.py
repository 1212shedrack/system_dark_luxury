from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from .models import Product, Category


class ProductForm(forms.ModelForm):
    # Text input with datalist suggestions so users can reuse or create categories
    category = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'list': 'category-suggestions',
            'placeholder': 'Select or type category (e.g. Beverages)',
            'autocomplete': 'off',
        }),
    )

    class Meta:
        model = Product
        fields = [
            'name',
            'category',
            'sku',
            'barcode',
            'price',
            'cost_price',
            'quantity',
            'unit',
            'allow_decimal',
            'description',
            'image',
            'is_active',
        ]
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Product name',
            }),
            'sku': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Optional internal SKU (e.g. DL-001)',
            }),
            'barcode': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Optional barcode / EAN / UPC',
            }),
            'price': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0',
                'placeholder': '0.00',
            }),
            'cost_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0',
                'placeholder': 'Optional unit cost (Admin only)',
            }),
            'quantity': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': 'any',
                'min': '0',
                'placeholder': '0',
            }),
            'unit': forms.Select(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Short description, brand, pack size, or notes...',
            }),
            'image': forms.ClearableFileInput(attrs={
                'class': 'form-control file-input-control',
                'accept': 'image/jpeg,image/png,image/webp',
            }),
        }
        labels = {
            'name': 'Product Name',
            'sku': 'SKU / Product Code',
            'barcode': 'Barcode',
            'price': 'Selling Price (TZS)',
            'cost_price': 'Cost Price (TZS)',
            'quantity': 'Stock Quantity',
            'unit': 'Unit of Measure',
            'allow_decimal': 'Allow fractional quantities (e.g. 0.5 kg)',
            'is_active': 'Product is active (visible in POS & Shop)',
        }

    def __init__(self, *args, include_cost_price=True, **kwargs):
        super().__init__(*args, **kwargs)

        # Preserve category name (never raw category_id) when editing an instance
        if self.instance and self.instance.pk:
            if self.instance.category_id and self.instance.category:
                self.initial['category'] = self.instance.category.name
            else:
                self.initial['category'] = ''

        # Preserve programmatic callers/tests that omit optional fields
        self.fields['unit'].required = False
        self.fields['allow_decimal'].required = False
        self.fields['is_active'].required = False
        self.fields['sku'].required = False
        self.fields['barcode'].required = False
        self.fields['cost_price'].required = False

        if not include_cost_price:
            self.fields.pop('cost_price', None)

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if not image:
            return image
        if not isinstance(image, UploadedFile):
            return image
        # Vercel Serverless Functions enforce a strict 4.5 MB request body limit.
        if getattr(image, 'size', 0) > 4 * 1024 * 1024:
            raise ValidationError(
                'Image files must be 4 MB or smaller for cloud upload.'
            )
        content_type = getattr(image, 'content_type', '').lower()
        if content_type and content_type not in (
            'image/jpeg',
            'image/jpg',
            'image/pjpeg',
            'image/png',
            'image/x-png',
            'image/webp',
        ):
            raise ValidationError(
                'Upload a valid JPEG, PNG, or WebP image.'
            )
        return image

    def clean_price(self):
        price = self.cleaned_data.get('price')
        if price is not None and price < Decimal('0'):
            raise ValidationError('Selling price cannot be negative.')
        return price

    def clean_cost_price(self):
        cost_price = self.cleaned_data.get('cost_price')
        if cost_price is not None and cost_price < Decimal('0'):
            raise ValidationError('Cost price cannot be negative.')
        return cost_price

    def clean_quantity(self):
        quantity = self.cleaned_data.get('quantity')
        if quantity is not None and quantity < Decimal('0'):
            raise ValidationError('Stock quantity cannot be negative.')
        return quantity

    def _clean_optional_unique(self, field_name, label):
        raw = self.cleaned_data.get(field_name)
        val = (raw or '').strip()
        if not val:
            return None
        qs = Product.objects.filter(**{f'{field_name}__iexact': val})
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError(
                f'A product with this {label} already exists.'
            )
        return val

    def clean_sku(self):
        return self._clean_optional_unique('sku', 'SKU')

    def clean_barcode(self):
        return self._clean_optional_unique('barcode', 'barcode')

    def clean_category(self):
        category_name = (self.cleaned_data.get('category') or '').strip()
        if not category_name:
            raise ValidationError('Please enter a category name.')

        existing = Category.objects.filter(name__iexact=category_name).first()
        if existing:
            return existing
        return Category.objects.create(name=category_name)

    def clean_unit(self):
        unit = self.cleaned_data.get('unit')
        if not unit:
            if self.instance and self.instance.pk and self.instance.unit:
                return self.instance.unit
            return 'piece'
        return unit

    def save(self, commit=True):
        product = super().save(commit=False)
        product.category = self.cleaned_data['category']

        # When omitted from POST (e.g. existing API/test payloads without UI flags),
        # keep existing values or sane creation defaults.
        if 'unit' not in self.data and not self.cleaned_data.get('unit'):
            product.unit = self.instance.unit if (self.instance and self.instance.pk) else 'piece'
        if 'status_fields_present' not in self.data and 'is_active' not in self.data:
            if not (self.instance and self.instance.pk):
                product.is_active = True
            else:
                product.is_active = self.instance.is_active

        if commit:
            product.save()

        return product
