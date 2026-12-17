from decimal import Decimal
from django.db import transaction

from products.models import Product
from products.units import (
    calculate_purchase_metrics,
    quantize_cost,
    quantize_money,
    quantize_qty,
    to_decimal,
)
from .models import StockMovement, StockPurchase


def compute_weighted_average_cost(current_qty, current_cost, added_qty, added_total_cost):
    """Compute new weighted average cost per base unit when adding purchased stock."""
    cur_qty = to_decimal(current_qty, Decimal('0'))
    add_qty = to_decimal(added_qty, Decimal('0'))
    add_cost = to_decimal(added_total_cost, Decimal('0'))
    if add_qty <= 0:
        return current_cost
    new_qty = cur_qty + add_qty
    if new_qty <= 0:
        return quantize_cost(add_cost / add_qty)
    if cur_qty <= 0 or current_cost is None:
        return quantize_cost(add_cost / add_qty)
    cur_val = cur_qty * to_decimal(current_cost, Decimal('0'))
    return quantize_cost((cur_val + add_cost) / new_qty)


def record_purchase(
    product,
    purchase_quantity,
    purchase_unit,
    conversion_factor,
    total_cost,
    user=None,
    note='',
    movement_type='purchase',
    reference='',
    increment_stock=True,
):
    """
    Atomically record a stock purchase, update product stock in base units,
    update weighted average cost_price, recalculate selling unit costs,
    and log a StockMovement.
    """
    qty_dec = to_decimal(purchase_quantity)
    factor_dec = to_decimal(conversion_factor, Decimal('1'))
    total_cost_dec = quantize_money(to_decimal(total_cost))

    base_qty, cost_per_base, cost_per_purchase = calculate_purchase_metrics(
        qty_dec,
        factor_dec,
        total_cost_dec,
    )
    unit_label = (purchase_unit or product.unit or 'piece').strip()[:60]

    with transaction.atomic():
        locked_product = Product.objects.select_for_update().get(pk=product.pk)
        qty_before = locked_product.quantity if increment_stock else Decimal('0')

        if increment_stock:
            new_wac = compute_weighted_average_cost(
                qty_before,
                locked_product.cost_price,
                base_qty,
                total_cost_dec,
            )
            qty_after = quantize_qty(qty_before + base_qty)
            locked_product.quantity = qty_after
        else:
            # Initial product creation where product.quantity was already set to base_qty
            new_wac = cost_per_base
            qty_after = locked_product.quantity

        locked_product.cost_price = new_wac
        locked_product.save(update_fields=['quantity', 'cost_price', 'updated_at'])
        locked_product.sync_selling_units()

        purchase = StockPurchase.objects.create(
            product=locked_product,
            purchase_quantity=quantize_qty(qty_dec),
            purchase_unit=unit_label,
            conversion_factor=factor_dec,
            base_quantity=base_qty,
            total_cost=total_cost_dec,
            unit_cost_per_purchase_unit=cost_per_purchase,
            unit_cost_per_base_unit=cost_per_base,
            note=note or '',
            created_by=user,
        )

        StockMovement.objects.create(
            product=locked_product,
            movement_type=movement_type,
            quantity=base_qty,
            quantity_before=qty_before,
            quantity_after=qty_after,
            unit_cost=cost_per_base,
            total_cost=total_cost_dec,
            purchase=purchase,
            reference=reference or f'PUR-{purchase.id}',
            note=note or f'Purchased {qty_dec} {unit_label} ({base_qty} {locked_product.unit})',
            created_by=user,
        )

    return purchase, locked_product
