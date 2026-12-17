from decimal import Decimal
from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from products.models import Product, ProductUnit
from products.units import format_decimal_clean, quantize_money, quantize_qty

User = get_user_model()


class Sale(models.Model):
    PAYMENT_CASH = 'cash'
    PAYMENT_MOBILE = 'mobile_money'
    PAYMENT_CARD = 'card'
    PAYMENT_CHOICES = [
        (PAYMENT_CASH,   'Cash'),
        (PAYMENT_MOBILE, 'Mobile Money'),
        (PAYMENT_CARD,   'Card'),
    ]

    STATUS_COMPLETED = 'completed'
    STATUS_REFUNDED = 'refunded'
    STATUS_CHOICES = [
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_REFUNDED,  'Refunded'),
    ]

    cashier = models.ForeignKey(User, on_delete=models.PROTECT,
                                related_name='sales')
    sale_number = models.CharField(max_length=20, unique=True, editable=False)
    payment_method = models.CharField(max_length=20,
                                      choices=PAYMENT_CHOICES,
                                      default=PAYMENT_CASH)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES,
                              default=STATUS_COMPLETED)
    total_amount = models.DecimalField(max_digits=12,
                                       decimal_places=2, default=0)
    total_cost = models.DecimalField(max_digits=12, decimal_places=2,
                                     null=True, blank=True)
    gross_profit = models.DecimalField(max_digits=12, decimal_places=2,
                                       null=True, blank=True)
    amount_paid = models.DecimalField(max_digits=12,
                                      decimal_places=2, default=0)
    change_due = models.DecimalField(max_digits=12,
                                     decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Sale {self.sale_number} — TZS {self.total_amount}"

    def save(self, *args, **kwargs):
        if not self.sale_number:
            self.sale_number = self._generate_sale_number()
        super().save(*args, **kwargs)

    def _generate_sale_number(self):
        prefix = f"POS-{timezone.now().strftime('%Y%m%d')}-"
        last_sale = (
            Sale.objects.filter(sale_number__startswith=prefix)
            .order_by('-sale_number')
            .values_list('sale_number', flat=True)
            .first()
        )
        if last_sale:
            try:
                next_num = int(last_sale.rsplit('-', 1)[-1]) + 1
            except ValueError:
                next_num = 1
        else:
            next_num = 1
        return f"{prefix}{next_num:04d}"

    @property
    def item_count(self):
        return sum(item.quantity for item in self.items.all())


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE,
                             related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    selling_unit = models.ForeignKey(
        ProductUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sale_items',
    )
    unit_name = models.CharField(max_length=60, blank=True, default='')
    conversion_factor = models.DecimalField(
        max_digits=12, decimal_places=6, default=Decimal('1.000000')
    )
    quantity = models.DecimalField(max_digits=10, decimal_places=3)
    base_quantity = models.DecimalField(
        max_digits=12, decimal_places=3, null=True, blank=True
    )
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    unit_cost = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True
    )
    base_unit_cost = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True
    )
    total_cost = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    gross_profit = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )

    class Meta:
        ordering = ['id']

    def save(self, *args, **kwargs):
        if self.base_quantity is None and self.quantity is not None:
            factor = self.conversion_factor or Decimal('1')
            self.base_quantity = quantize_qty(Decimal(str(self.quantity)) * factor)
        if not self.unit_name and self.product_id:
            self.unit_name = self.product.unit
        super().save(*args, **kwargs)

    @property
    def effective_base_quantity(self):
        if self.base_quantity is not None:
            return self.base_quantity
        factor = self.conversion_factor or Decimal('1')
        return quantize_qty(self.quantity * factor)

    @property
    def display_unit(self):
        return self.unit_name or (self.product.unit if self.product_id else '')

    @property
    def display_quantity(self):
        return format_decimal_clean(self.quantity)

    def __str__(self):
        unit_txt = f" ({self.display_unit})" if self.display_unit else ""
        return f"{self.quantity}{unit_txt} × {self.product.name}"

    @property
    def subtotal(self):
        return quantize_money(self.unit_price * self.quantity)
