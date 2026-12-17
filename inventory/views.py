from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from accounts.decorators import admin_required
from accounts.models import ShopSettings
from products.models import Product
from products.units import to_decimal
from .models import StockMovement, StockPurchase
from .services import record_purchase


@admin_required
def stock_overview(request):
    products = Product.objects.filter(is_active=True).select_related('category').order_by('quantity')
    low_threshold = ShopSettings.get().low_stock_alert

    # tag stock level on each product
    for p in products:
        if p.quantity == 0:
            p.stock_status = 'out'
        elif p.quantity <= low_threshold:
            p.stock_status = 'low'
        else:
            p.stock_status = 'ok'

    out_of_stock = [p for p in products if p.stock_status == 'out']
    low_stock = [p for p in products if p.stock_status == 'low']
    recent_purchases = StockPurchase.objects.select_related('product', 'created_by')[:10]

    return render(request, 'inventory/overview.html', {
        'products':         products,
        'out_of_stock':     out_of_stock,
        'low_stock':        low_stock,
        'total_products':   products.count(),
        'recent_purchases': recent_purchases,
    })


@admin_required
def stock_log(request):
    movements = StockMovement.objects.select_related('product',
                                                     'created_by').all()

    product_filter = request.GET.get('product')
    type_filter = request.GET.get('type')

    if product_filter:
        movements = movements.filter(product__id=product_filter)
    if type_filter:
        movements = movements.filter(movement_type=type_filter)

    products = Product.objects.filter(is_active=True)

    return render(request, 'inventory/log.html', {
        'movements':      movements[:200],
        'products':       products,
        'movement_types': StockMovement.MOVEMENT_TYPES,
        'product_filter': product_filter,
        'type_filter':    type_filter,
    })


@admin_required
@require_POST
def restock_product(request, pk):
    product = get_object_or_404(Product, pk=pk)

    try:
        qty = Decimal(str(request.POST.get('quantity', '0')))
    except (InvalidOperation, TypeError, ValueError):
        qty = Decimal('0')

    note = request.POST.get('note', '').strip()
    total_purchase_cost_raw = (request.POST.get('total_cost') or '').strip()
    purchase_unit = (request.POST.get('purchase_unit') or product.unit or 'piece').strip()
    conversion_factor = to_decimal(request.POST.get('conversion_factor'), Decimal('1'))

    if qty <= 0:
        messages.error(request, 'Quantity must be greater than zero.')
        return redirect('inventory:overview')

    if conversion_factor is None or conversion_factor <= 0:
        messages.error(request, 'Conversion factor must be greater than zero.')
        return redirect('inventory:overview')

    base_qty_to_add = qty * conversion_factor
    if not product.allow_decimal and base_qty_to_add != base_qty_to_add.to_integral_value():
        messages.error(request, f'Fractional quantity is not allowed for "{product.name}".')
        return redirect('inventory:overview')

    if total_purchase_cost_raw != '':
        total_cost = to_decimal(total_purchase_cost_raw)
        if total_cost is None or total_cost < 0:
            messages.error(request, 'Purchase cost must be a valid non-negative amount.')
            return redirect('inventory:overview')

        purchase, updated_product = record_purchase(
            product=product,
            purchase_quantity=qty,
            purchase_unit=purchase_unit,
            conversion_factor=conversion_factor,
            total_cost=total_cost,
            user=request.user,
            note=note,
            movement_type='restock',
            increment_stock=True,
        )
        messages.success(
            request,
            f'Recorded {purchase.base_quantity} {updated_product.unit} for "{updated_product.name}" '
            f'(Weighted avg cost: TZS {updated_product.cost_price:,.2f} / {updated_product.unit}).',
        )
    else:
        with transaction.atomic():
            locked = Product.objects.select_for_update().get(pk=product.pk)
            qty_before = locked.quantity
            locked.quantity += base_qty_to_add
            locked.save(update_fields=['quantity'])

            StockMovement.objects.create(
                product=locked,
                movement_type='restock',
                quantity=+base_qty_to_add,
                quantity_before=qty_before,
                quantity_after=locked.quantity,
                unit_cost=locked.cost_price,
                note=note,
                created_by=request.user,
            )
        messages.success(request, f'{base_qty_to_add} {product.unit} added to "{product.name}".')

    return redirect('inventory:overview')
