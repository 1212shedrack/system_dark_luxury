from decimal import Decimal
from django.db import models
from django.db.models import Q
from django.contrib.auth import get_user_model
from products.models import Product

User = get_user_model()


class StockPurchase(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='purchases',
    )
    purchase_quantity = models.DecimalField(max_digits=12, decimal_places=3)
    purchase_unit = models.CharField(max_length=60, default='piece')
    conversion_factor = models.DecimalField(
        max_digits=12,
        decimal_places=6,
        default=Decimal('1.000000'),
    )
    base_quantity = models.DecimalField(max_digits=12, decimal_places=3)
    total_cost = models.DecimalField(max_digits=12, decimal_places=2)
    unit_cost_per_purchase_unit = models.DecimalField(max_digits=12, decimal_places=4)
    unit_cost_per_base_unit = models.DecimalField(max_digits=12, decimal_places=4)
    note = models.TextField(blank=True, default='')
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(purchase_quantity__gt=0),
                name='stockpurchase_qty_gt_0',
            ),
            models.CheckConstraint(
                condition=Q(conversion_factor__gt=0),
                name='stockpurchase_factor_gt_0',
            ),
            models.CheckConstraint(
                condition=Q(total_cost__gte=0),
                name='stockpurchase_cost_gte_0',
            ),
        ]

    def __str__(self):
        return (
            f"Purchase: {self.purchase_quantity} {self.purchase_unit} "
            f"of {self.product.name} (TZS {self.total_cost})"
        )


class StockMovement(models.Model):
    MOVEMENT_TYPES = [
        ('sale',        'POS Sale'),
        ('order',       'Online Order'),
        ('refund',      'Refund'),
        ('restock',     'Restock'),
        ('purchase',    'Purchase'),
        ('adjustment',  'Manual Adjustment'),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE,
                                related_name='movements')
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPES)
    # negative = stock out, positive = stock in (always in product's base unit)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    quantity_before = models.DecimalField(max_digits=12, decimal_places=3)
    quantity_after = models.DecimalField(max_digits=12, decimal_places=3)
    unit_cost = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True
    )
    total_cost = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    purchase = models.ForeignKey(
        StockPurchase,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='stock_movements',
    )
    # sale number or order id
    reference = models.CharField(max_length=50, blank=True)
    note = models.TextField(blank=True)
    created_by = models.ForeignKey(User,
                                   on_delete=models.SET_NULL,
                                   null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        direction = 'out' if self.quantity < 0 else 'in'
        return (
            f"{self.product.name} — "
            f"{abs(self.quantity)} {direction} "
            f"({self.movement_type})"
        )
