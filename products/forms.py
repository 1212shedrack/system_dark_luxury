import json
from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from .models import Category, Product, ProductUnit
from .units import (
    calculate_purchase_metrics,
    calculate_unit_pricing,
    quantize_cost,
    quantize_money,
    quantize_qty,
    to_decimal,
)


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

    purchase_quantity = forms.DecimalField(
        required=False,
        min_value=Decimal('0.001'),
        max_digits=12,
        decimal_places=3,
        label='Purchase Quantity',
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'step': 'any',
            'min': '0',
            'placeholder': 'e.g. 50',
        }),
    )
    purchase_unit = forms.CharField(
        required=False,
        max_length=60,
        label='Purchase Unit',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'list': 'purchase-unit-suggestions',
            'placeholder': 'e.g. Sack, Carton, kg, ltr',
            'autocomplete': 'off',
        }),
    )
    purchase_conversion_factor = forms.DecimalField(
        required=False,
        min_value=Decimal('0.000001'),
        max_digits=12,
        decimal_places=6,
        initial=Decimal('1'),
        label='Base Units per Purchase Unit',
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'step': 'any',
            'min': '0.000001',
            'placeholder': '1',
        }),
    )
    total_purchase_cost = forms.DecimalField(
        required=False,
        min_value=Decimal('0'),
        max_digits=12,
        decimal_places=2,
        label='Total Purchase Cost (TZS)',
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'step': '0.01',
            'min': '0',
            'placeholder': 'e.g. 150000',
        }),
    )
    selling_units_json = forms.CharField(
        required=False,
        widget=forms.HiddenInput(),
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
                'step': '0.0001',
                'min': '0',
                'placeholder': 'Auto-calculated or manual unit cost',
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
            'price': 'Selling Price per Base Unit (TZS)',
            'cost_price': 'Buying Price per Base Unit (TZS)',
            'quantity': 'Stock Quantity (Base Units)',
            'unit': 'Base Unit (Primary Inventory Unit)',
            'allow_decimal': 'Allow fractional quantities (e.g. 0.5 kg)',
            'is_active': 'Product is active (visible in POS & Shop)',
        }

    def __init__(self, *args, include_cost_price=True, user=None, **kwargs):
        self.include_cost_price = include_cost_price
        self.request_user = user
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
        self.fields['quantity'].required = False

        if not include_cost_price:
            for field_name in (
                'cost_price',
                'purchase_quantity',
                'purchase_unit',
                'purchase_conversion_factor',
                'total_purchase_cost',
            ):
                self.fields.pop(field_name, None)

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

    def clean_selling_units_json(self):
        raw = (self.cleaned_data.get('selling_units_json') or '').strip()
        if not raw:
            return None
        try:
            items = json.loads(raw)
        except (TypeError, ValueError):
            raise ValidationError('Invalid selling unit configuration data.')

        if not isinstance(items, list):
            raise ValidationError('Selling unit configuration must be a list.')

        cleaned_units = []
        seen_names = set()
        for idx, entry in enumerate(items):
            if not isinstance(entry, dict):
                raise ValidationError('Invalid selling unit entry.')
            name = (entry.get('name') or '').strip()
            if not name:
                raise ValidationError(f'Selling unit row {idx + 1} requires a unit name.')
            name_key = name.lower()
            if name_key in seen_names:
                raise ValidationError(f'Duplicate selling unit name: "{name}".')
            seen_names.add(name_key)

            factor = to_decimal(entry.get('conversion_factor'))
            if factor is None or factor <= 0:
                raise ValidationError(
                    f'Selling unit "{name}" must have a conversion factor greater than zero.'
                )

            is_overridden = bool(entry.get('is_price_overridden', False)) and self.include_cost_price
            override_price = to_decimal(entry.get('selling_price')) if is_overridden else None
            if is_overridden and (override_price is None or override_price < 0):
                raise ValidationError(
                    f'Selling unit "{name}" has an invalid overridden selling price.'
                )

            unit_id = entry.get('id')
            try:
                unit_id = int(unit_id) if unit_id not in (None, '', 'null') else None
            except (TypeError, ValueError):
                unit_id = None

            cleaned_units.append({
                'id': unit_id,
                'name': name[:60],
                'conversion_factor': factor,
                'is_price_overridden': is_overridden,
                'selling_price': override_price,
                'is_active': bool(entry.get('is_active', True)),
                'is_default': bool(entry.get('is_default', False)),
                'sort_order': idx,
            })
        return cleaned_units

    def clean(self):
        cleaned = super().clean()
        is_edit = bool(self.instance and self.instance.pk)
        p_qty = cleaned.get('purchase_quantity') if self.include_cost_price else None
        p_cost = cleaned.get('total_purchase_cost') if self.include_cost_price else None
        p_factor = cleaned.get('purchase_conversion_factor') if self.include_cost_price else None
        qty = cleaned.get('quantity')

        has_purchase_input = self.include_cost_price and (p_qty is not None or p_cost is not None)
        if has_purchase_input:
            if p_qty is None:
                self.add_error('purchase_quantity', 'Enter purchase quantity along with purchase cost.')
            if p_cost is None:
                self.add_error('total_purchase_cost', 'Enter total purchase cost along with purchase quantity.')
            if p_qty is not None and p_cost is not None:
                factor = p_factor if p_factor is not None else Decimal('1')
                try:
                    base_units, cost_per_base, _ = calculate_purchase_metrics(p_qty, factor, p_cost)
                except ValueError as exc:
                    raise ValidationError(str(exc))
                cleaned['_purchase_base_units'] = base_units
                cleaned['_purchase_cost_per_base'] = cost_per_base
                cleaned['_purchase_factor'] = factor
                if not is_edit:
                    if qty is None or qty == Decimal('0'):
                        cleaned['quantity'] = base_units
                    cleaned['cost_price'] = cost_per_base
        elif qty is None:
            if is_edit:
                cleaned['quantity'] = self.instance.quantity
            else:
                self.add_error('quantity', 'This field is required.')

        return cleaned

    def save(self, commit=True):
        is_edit = bool(self.instance and self.instance.pk)
        existing_qty = self.instance.quantity if is_edit else Decimal('0')

        product = super().save(commit=False)
        product.category = self.cleaned_data['category']

        # When omitted from POST (e.g. existing API/test payloads without UI flags),
        # keep existing values or sane creation defaults.
        if 'unit' not in self.data and not self.cleaned_data.get('unit'):
            product.unit = self.instance.unit if is_edit else 'piece'
        if 'status_fields_present' not in self.data and 'is_active' not in self.data:
            if not is_edit:
                product.is_active = True
            else:
                product.is_active = self.instance.is_active

        if not commit:
            return product

        has_purchase = '_purchase_base_units' in self.cleaned_data
        with transaction.atomic():
            if is_edit and has_purchase:
                # Preserve pre-purchase stock quantity so record_purchase() adds the batch atomically
                product.quantity = existing_qty
            product.save()

            # Persist configured selling units if submitted, otherwise sync existing ones
            units_payload = self.cleaned_data.get('selling_units_json')
            if units_payload is not None:
                self._save_selling_units(product, units_payload)
            else:
                product.sync_selling_units()

            if has_purchase:
                from inventory.services import record_purchase

                p_unit = (self.cleaned_data.get('purchase_unit') or product.unit or 'piece').strip()
                record_purchase(
                    product=product,
                    purchase_quantity=self.cleaned_data['purchase_quantity'],
                    purchase_unit=p_unit,
                    conversion_factor=self.cleaned_data['_purchase_factor'],
                    total_cost=self.cleaned_data['total_purchase_cost'],
                    user=self.request_user,
                    note='Initial product purchase' if not is_edit else 'Purchase batch via Product Edit',
                    movement_type='purchase' if is_edit else 'restock',
                    increment_stock=is_edit,
                )
                product.refresh_from_db()

        return product

    def _save_selling_units(self, product, units_payload):
        existing_map = {u.id: u for u in product.selling_units.all()}
        kept_ids = []

        for item in units_payload:
            pricing = calculate_unit_pricing(
                base_selling_price=product.price,
                base_buying_cost=product.cost_price,
                conversion_factor=item['conversion_factor'],
                override_price=item['selling_price'],
                is_price_overridden=item['is_price_overridden'],
            )
            unit_obj = existing_map.get(item['id']) if item['id'] else None
            if unit_obj is None:
                unit_obj = product.selling_units.filter(name__iexact=item['name']).first()
            if unit_obj is None:
                unit_obj = ProductUnit(product=product)

            unit_obj.name = item['name']
            unit_obj.conversion_factor = item['conversion_factor']
            unit_obj.buying_cost = pricing['buying_cost']
            unit_obj.calculated_selling_price = pricing['calculated_selling_price']
            unit_obj.selling_price = pricing['selling_price']
            unit_obj.is_price_overridden = pricing['is_price_overridden']
            unit_obj.is_active = item['is_active']
            unit_obj.is_default = item['is_default']
            unit_obj.sort_order = item['sort_order']
            unit_obj.save()
            kept_ids.append(unit_obj.id)

        product.selling_units.exclude(id__in=kept_ids).delete()
