from decimal import Decimal
from django.db import models
from django.db.models import Q

from .units import calculate_unit_pricing, format_decimal_clean, quantize_money


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Product(models.Model):

    UNIT_CHOICES = [
        ('piece',  'Piece'),
        ('kg',     'Kilogram (kg)'),
        ('g',      'Gram (g)'),
        ('ltr',    'Litre (ltr)'),
        ('ml',     'Millilitre (ml)'),
        ('pkt',    'Packet (pkt)'),
        ('box',    'Box'),
        ('dozen',  'Dozen'),
        ('bottle', 'Bottle'),
        ('carton', 'Carton'),
        ('sack',   'Sack'),
    ]

    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=200)
    sku = models.CharField(max_length=50, unique=True, blank=True, null=True)
    barcode = models.CharField(max_length=80, unique=True, blank=True, null=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES, default='piece')
    allow_decimal = models.BooleanField(
        default=False,
        help_text='Allow selling fractional quantities e.g. 0.5 kg',
    )
    price = models.DecimalField(max_digits=12, decimal_places=2)
    cost_price = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        blank=True,
        null=True,
    )
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='products/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    def get_stock_status(self, low_threshold=5):
        if self.quantity <= 0:
            return 'out'
        if self.quantity <= low_threshold:
            return 'low'
        return 'in'

    @property
    def display_quantity(self):
        if self.quantity is None:
            return '0'
        return format_decimal_clean(self.quantity)

    def sync_selling_units(self):
        """Recalculate all configured selling units when base price or cost changes."""
        for su in self.selling_units.all():
            su.recalculate(save=True)

    def get_active_selling_units(self):
        return list(self.selling_units.filter(is_active=True).order_by('sort_order', '-conversion_factor', 'id'))

    def get_pos_units_payload(self):
        """Return active selling units for POS UI, falling back to base unit when none are configured."""
        units = self.get_active_selling_units()
        if not units:
            return [{
                'id': None,
                'name': f'1 {self.unit}',
                'conversion_factor': '1',
                'selling_price': str(self.price),
                'is_overridden': False,
                'is_default': True,
            }]
        return [{
            'id': u.id,
            'name': u.name,
            'conversion_factor': format_decimal_clean(u.conversion_factor),
            'selling_price': str(u.selling_price),
            'is_overridden': u.is_price_overridden,
            'is_default': u.is_default,
        } for u in units]

    def __str__(self):
        return f"{self.name} ({self.unit})"


class ProductUnit(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='selling_units',
    )
    name = models.CharField(max_length=60)
    conversion_factor = models.DecimalField(max_digits=12, decimal_places=6)
    buying_cost = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        blank=True,
        null=True,
    )
    calculated_selling_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    selling_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    is_price_overridden = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sort_order', '-conversion_factor', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'name'],
                name='unique_product_unit_name',
            ),
            models.CheckConstraint(
                condition=Q(conversion_factor__gt=0),
                name='productunit_conversion_factor_gt_0',
            ),
        ]
        indexes = [
            models.Index(fields=['product', 'is_active'], name='produnit_prod_active_idx'),
        ]

    @property
    def effective_buying_cost(self):
        if self.buying_cost is not None:
            return quantize_money(self.buying_cost)
        if self.product_id and self.product.cost_price is not None:
            return quantize_money(self.product.cost_price * self.conversion_factor)
        return None

    @property
    def expected_profit(self):
        cost = self.effective_buying_cost
        if cost is None:
            return None
        return quantize_money(self.selling_price - cost)

    @property
    def display_factor(self):
        return format_decimal_clean(self.conversion_factor)

    def recalculate(self, save=False):
        pricing = calculate_unit_pricing(
            base_selling_price=self.product.price,
            base_buying_cost=self.product.cost_price,
            conversion_factor=self.conversion_factor,
            override_price=self.selling_price,
            is_price_overridden=self.is_price_overridden,
        )
        self.calculated_selling_price = pricing['calculated_selling_price']
        self.selling_price = pricing['selling_price']
        self.buying_cost = pricing['buying_cost']
        self.is_price_overridden = pricing['is_price_overridden']
        if save:
            self.save(update_fields=[
                'calculated_selling_price',
                'selling_price',
                'buying_cost',
                'is_price_overridden',
                'updated_at',
            ])

    def reset_to_automatic(self, save=True):
        self.is_price_overridden = False
        self.recalculate(save=save)

    def save(self, *args, **kwargs):
        if self.product_id and not kwargs.get('update_fields'):
            self.recalculate(save=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} — {self.name} (x{self.display_factor})"

