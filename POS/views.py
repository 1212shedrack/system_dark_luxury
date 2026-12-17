import json
from decimal import Decimal, InvalidOperation
from datetime import datetime
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_POST, require_GET
from django.http import JsonResponse
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from products.models import Product, ProductUnit
from products.units import (
    format_decimal_clean,
    quantize_cost,
    quantize_money,
    quantize_qty,
)
from inventory.services import compute_weighted_average_cost
from .models import Sale, SaleItem
from .decorators import cashier_or_admin_required


def _serialize_pos_product(product):
    return {
        'id':               product.id,
        'name':             product.name,
        'sku':              product.sku or '',
        'barcode':          product.barcode or '',
        'unit':             product.unit,
        'price':            str(product.price),
        'quantity':         float(product.quantity),
        'display_quantity': product.display_quantity,
        'allow_decimal':    product.allow_decimal,
        'image':            product.image.url if product.image else '',
        'units':            product.get_pos_units_payload(),
    }


# ══════════════════════════════════════════════
# POS SCREEN
# ══════════════════════════════════════════════

@cashier_or_admin_required
def pos_screen(request):
    products = (
        Product.objects.filter(
            is_active=True,
            quantity__gt=0,
        )
        .select_related('category')
        .prefetch_related('selling_units')
        .order_by('category', 'name')
    )

    pos_products_map = {
        str(p.id): _serialize_pos_product(p)
        for p in products
    }

    today_sales = Sale.objects.filter(
        created_at__date=timezone.now().date(),
        status=Sale.STATUS_COMPLETED
    )
    today_total = today_sales.aggregate(
        t=Sum('total_amount'))['t'] or 0

    return render(request, 'pos/screen.html', {
        'products':         products,
        'pos_products_map': pos_products_map,
        'today_count':      today_sales.count(),
        'today_total':      today_total,
    })


# ══════════════════════════════════════════════
# PROCESS SALE
# ══════════════════════════════════════════════

@cashier_or_admin_required
@require_POST
def process_sale(request):
    try:
        data = json.loads(request.body)
        cart_items = data.get('items', [])
        payment_method = data.get('payment_method', Sale.PAYMENT_CASH)
        valid_payment_methods = dict(Sale.PAYMENT_CHOICES)
        if payment_method not in valid_payment_methods:
            return JsonResponse(
                {'success': False, 'error': 'Invalid payment method.'},
                status=400,
            )

        try:
            amount_paid = Decimal(str(data.get('amount_paid', 0)))
        except (InvalidOperation, TypeError, ValueError):
            return JsonResponse(
                {'success': False, 'error': 'Invalid payment amount.'},
                status=400,
            )

        if amount_paid < 0:
            return JsonResponse(
                {'success': False, 'error': 'Payment amount cannot be negative.'},
                status=400,
            )

        notes = data.get('notes', '')

        if not cart_items:
            return JsonResponse(
                {'success': False, 'error': 'Cart is empty.'}, status=400)

        with transaction.atomic():
            sale = Sale.objects.create(
                cashier=request.user,
                payment_method=payment_method,
                amount_paid=amount_paid,
                notes=notes,
            )

            total = Decimal('0')
            total_cost_sum = Decimal('0')
            all_items_have_cost = True
            any_item_has_cost = False

            for entry in cart_items:
                try:
                    product_id = entry['product_id']
                    quantity = Decimal(str(entry['quantity']))
                except (KeyError, InvalidOperation, TypeError, ValueError):
                    raise ValueError("Invalid item payload.")

                selling_unit_id = entry.get('selling_unit_id')

                try:
                    product = Product.objects.select_for_update().get(
                        pk=product_id, is_active=True
                    )
                except Product.DoesNotExist:
                    raise ValueError("Product not found or inactive.")

                if quantity <= 0:
                    raise ValueError(
                        f"Invalid quantity for {product.name}.")

                selling_unit = None
                if selling_unit_id not in (None, '', 'null'):
                    try:
                        selling_unit = ProductUnit.objects.get(
                            pk=selling_unit_id,
                            product=product,
                            is_active=True,
                        )
                    except (ProductUnit.DoesNotExist, ValueError, TypeError):
                        raise ValueError(
                            f"Selected selling unit is invalid or inactive for '{product.name}'."
                        )
                    unit_price = selling_unit.selling_price
                    unit_name = selling_unit.name
                    conversion_factor = selling_unit.conversion_factor
                else:
                    unit_price = product.price
                    unit_name = product.unit
                    conversion_factor = Decimal('1.000000')

                if not product.allow_decimal and quantity != quantity.to_integral_value():
                    raise ValueError(
                        f"Fractional quantity is not allowed for '{product.name}'."
                    )

                base_qty = quantize_qty(quantity * conversion_factor)
                if base_qty <= 0:
                    raise ValueError(f"Invalid quantity for {product.name}.")

                if product.quantity < base_qty:
                    raise ValueError(
                        f"Not enough stock for '{product.name}'. "
                        f"Available: {product.display_quantity} {product.unit}.")

                line_total = quantize_money(unit_price * quantity)
                base_unit_cost = product.cost_price
                if base_unit_cost is not None:
                    unit_cost = quantize_cost(base_unit_cost * conversion_factor)
                    item_total_cost = quantize_money(base_unit_cost * base_qty)
                    item_profit = quantize_money(line_total - item_total_cost)
                    any_item_has_cost = True
                    total_cost_sum += item_total_cost
                else:
                    unit_cost = None
                    item_total_cost = None
                    item_profit = None
                    all_items_have_cost = False

                SaleItem.objects.create(
                    sale=sale,
                    product=product,
                    selling_unit=selling_unit,
                    unit_name=unit_name,
                    conversion_factor=conversion_factor,
                    quantity=quantity,
                    base_quantity=base_qty,
                    unit_price=unit_price,
                    unit_cost=unit_cost,
                    base_unit_cost=base_unit_cost,
                    total_cost=item_total_cost,
                    gross_profit=item_profit,
                )
                total += line_total

                qty_before = product.quantity
                product.quantity = quantize_qty(product.quantity - base_qty)
                product.save(update_fields=['quantity'])

                # Log stock movement directly in base units
                from inventory.models import StockMovement
                StockMovement.objects.create(
                    product=product,
                    movement_type='sale',
                    quantity=-base_qty,
                    quantity_before=qty_before,
                    quantity_after=product.quantity,
                    unit_cost=base_unit_cost,
                    total_cost=-item_total_cost if item_total_cost is not None else None,
                    reference=sale.sale_number,
                    note=f"Sold {format_decimal_clean(quantity)} x {unit_name}",
                    created_by=request.user,
                )

            if amount_paid < total:
                raise ValueError(
                    f"Insufficient amount paid. Total is {total}."
                )

            sale.total_amount = quantize_money(total)
            sale.change_due = quantize_money(amount_paid - total)
            if any_item_has_cost:
                sale.total_cost = quantize_money(total_cost_sum)
                sale.gross_profit = (
                    quantize_money(total - total_cost_sum)
                    if all_items_have_cost
                    else None
                )
            sale.save(update_fields=['total_amount', 'change_due', 'total_cost', 'gross_profit'])

        return JsonResponse({
            'success':     True,
            'sale_id':     sale.id,
            'sale_number': sale.sale_number,
            'total':       str(sale.total_amount),
            'change':      str(sale.change_due),
        })

    except (ValueError, json.JSONDecodeError) as e:
        return JsonResponse(
            {'success': False, 'error': str(e)}, status=400)
    except Exception:
        return JsonResponse(
            {'success': False,
             'error': 'Sale failed. Please try again.'}, status=500)


# ══════════════════════════════════════════════
# RECEIPT
# ══════════════════════════════════════════════

@cashier_or_admin_required
def receipt(request, sale_id):
    sale = get_object_or_404(Sale, pk=sale_id)
    return render(request, 'pos/receipt.html', {'sale': sale})


# ══════════════════════════════════════════════
# SALE HISTORY
# ══════════════════════════════════════════════

@cashier_or_admin_required
def sale_history(request):
    date_str = request.GET.get('date')
    if date_str:
        try:
            filter_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            filter_date = timezone.now().date()
    else:
        filter_date = timezone.now().date()

    sales = Sale.objects.filter(
        created_at__date=filter_date
    ).prefetch_related('items__product')

    daily_total = sales.filter(
        status=Sale.STATUS_COMPLETED
    ).aggregate(t=Sum('total_amount'))['t'] or 0

    return render(request, 'pos/history.html', {
        'sales':       sales,
        'filter_date': filter_date,
        'daily_total': daily_total,
    })


# ══════════════════════════════════════════════
# REFUND
# ══════════════════════════════════════════════

@cashier_or_admin_required
@require_POST
def refund_sale(request, sale_id):
    sale = get_object_or_404(Sale, pk=sale_id)

    if sale.status == Sale.STATUS_REFUNDED:
        messages.error(request, 'This sale has already been refunded.')
        return redirect('pos:history')

    with transaction.atomic():
        for item in sale.items.select_related('product').all():
            product = Product.objects.select_for_update().get(pk=item.product_id)
            restore_qty = item.effective_base_quantity
            qty_before = product.quantity
            if item.base_unit_cost is not None:
                returned_cost_total = quantize_money(item.base_unit_cost * restore_qty)
                product.cost_price = compute_weighted_average_cost(
                    qty_before,
                    product.cost_price,
                    restore_qty,
                    returned_cost_total,
                )
            product.quantity = quantize_qty(qty_before + restore_qty)
            product.save(update_fields=['quantity', 'cost_price'])
            if item.base_unit_cost is not None:
                product.sync_selling_units()

            from inventory.models import StockMovement
            StockMovement.objects.create(
                product=product,
                movement_type='refund',
                quantity=+restore_qty,
                quantity_before=qty_before,
                quantity_after=product.quantity,
                unit_cost=item.base_unit_cost,
                total_cost=item.total_cost,
                reference=sale.sale_number,
                note=f"Refunded {item.display_quantity} x {item.display_unit}",
                created_by=request.user,
            )

        sale.status = Sale.STATUS_REFUNDED
        sale.save(update_fields=['status'])

    messages.success(
        request,
        f'Sale {sale.sale_number} refunded. Stock restored.')
    return redirect('pos:history')

# ══════════════════════════════════════════════
# AJAX — PRODUCT SEARCH
# ══════════════════════════════════════════════


@cashier_or_admin_required
@require_GET
def product_search(request):
    q = request.GET.get('q', '').strip()
    if len(q) < 1:
        return JsonResponse({'results': []})

    products = (
        Product.objects.filter(
            is_active=True,
            quantity__gt=0,
        )
        .filter(
            Q(name__icontains=q)
            | Q(sku__icontains=q)
            | Q(barcode__icontains=q)
            | Q(category__name__icontains=q)
        )
        .prefetch_related('selling_units')[:10]
    )

    return JsonResponse({'results': [_serialize_pos_product(p) for p in products]})


# ══════════════════════════════════════════════
# AJAX — PRODUCT DETAIL
# ══════════════════════════════════════════════

@cashier_or_admin_required
@require_GET
def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.prefetch_related('selling_units'),
        pk=pk,
        is_active=True,
    )
    return JsonResponse(_serialize_pos_product(product))
