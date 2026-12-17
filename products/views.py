import csv
import json
import logging
from django.contrib import messages
from django.core.exceptions import SuspiciousFileOperation
from django.core.paginator import Paginator
from django.db.models import ProtectedError, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from botocore.exceptions import BotoCoreError, ClientError

from accounts.decorators import admin_required, cashier_or_admin_required
from accounts.models import ShopSettings
from .forms import ProductForm
from .models import Category, Product
from .units import (
    PURCHASE_UNIT_SUGGESTIONS,
    SELLING_UNIT_PRESETS,
    format_decimal_clean,
)

logger = logging.getLogger(__name__)


def _is_admin_user(user):
    return bool(
        user.is_authenticated and (user.is_superuser or getattr(user, 'role', '') == 'admin')
    )


def _filter_products_queryset(request, base_qs, low_threshold, allow_status_filter=False):
    q = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '').strip()
    stock_filter = request.GET.get('stock', '').strip()
    status_filter = request.GET.get('status', '').strip() if allow_status_filter else ''
    sort = request.GET.get('sort', '').strip()

    qs = base_qs.select_related('category').prefetch_related('selling_units')

    if q:
        search_q = (
            Q(name__icontains=q)
            | Q(sku__icontains=q)
            | Q(barcode__icontains=q)
            | Q(category__name__icontains=q)
        )
        if q.isdigit():
            search_q |= Q(id=int(q))
        qs = qs.filter(search_q)

    if category_id.isdigit():
        qs = qs.filter(category_id=int(category_id))

    if stock_filter == 'in':
        qs = qs.filter(quantity__gt=low_threshold)
    elif stock_filter == 'low':
        qs = qs.filter(quantity__gt=0, quantity__lte=low_threshold)
    elif stock_filter == 'out':
        qs = qs.filter(quantity__lte=0)

    if allow_status_filter:
        if status_filter == 'active':
            qs = qs.filter(is_active=True)
        elif status_filter == 'inactive':
            qs = qs.filter(is_active=False)

    sort_map = {
        'newest': '-created_at',
        'name': 'name',
        'name_desc': '-name',
        'price_asc': 'price',
        'price_desc': '-price',
        'stock_asc': 'quantity',
        'stock_desc': '-quantity',
    }
    order_field = sort_map.get(sort, '-created_at' if allow_status_filter else 'name')
    qs = qs.order_by(order_field, 'id')

    return qs, {
        'q': q,
        'category_id': category_id,
        'stock_filter': stock_filter,
        'status_filter': status_filter,
        'sort': sort or ('newest' if allow_status_filter else 'name'),
    }


def _annotate_stock_status(products, low_threshold):
    for product in products:
        product.stock_status = product.get_stock_status(low_threshold)
    return products


# VIEW PRODUCTS (ALL USERS)
def product_list(request):
    shop_settings = ShopSettings.get()
    low_threshold = shop_settings.low_stock_alert
    per_page = max(1, shop_settings.items_per_page or 20)

    qs, filters = _filter_products_queryset(
        request,
        Product.objects.filter(is_active=True),
        low_threshold,
        allow_status_filter=False,
    )
    paginator = Paginator(qs, per_page)
    page_obj = paginator.get_page(request.GET.get('page'))
    _annotate_stock_status(page_obj.object_list, low_threshold)

    return render(request, 'products/product_list.html', {
        'products': page_obj,
        'page_obj': page_obj,
        'categories': Category.objects.order_by('name'),
        'low_threshold': low_threshold,
        **filters,
    })


# PRODUCT DETAIL (CUSTOMERS & STAFF)
def product_detail(request, pk):
    is_admin = _is_admin_user(request.user)
    if is_admin:
        product = get_object_or_404(Product.objects.select_related('category'), pk=pk)
    else:
        product = get_object_or_404(
            Product.objects.select_related('category'),
            pk=pk,
            is_active=True,
        )

    shop_settings = ShopSettings.get()
    low_threshold = shop_settings.low_stock_alert
    product.stock_status = product.get_stock_status(low_threshold)

    origin = request.GET.get('from', '').strip()
    if origin == 'cart':
        back_url = reverse('cart:cart_detail')
        back_label = 'Back to Cart'
    elif origin == 'manage' and is_admin:
        back_url = reverse('manage_products')
        back_label = 'Back to Product Management'
    else:
        back_url = reverse('product_list')
        back_label = 'Back to Products'

    profit_margin = None
    if is_admin and product.cost_price is not None:
        profit_margin = product.price - product.cost_price

    selling_units = (
        product.selling_units.all()
        if is_admin
        else product.selling_units.filter(is_active=True)
    )

    return render(request, 'products/product_detail.html', {
        'product': product,
        'selling_units': selling_units,
        'show_cost_price': is_admin,
        'is_admin': is_admin,
        'profit_margin': profit_margin,
        'low_threshold': low_threshold,
        'back_url': back_url,
        'back_label': back_label,
    })


# ADMIN PANEL
@admin_required
def manage_products(request):
    shop_settings = ShopSettings.get()
    low_threshold = shop_settings.low_stock_alert
    per_page = max(1, shop_settings.items_per_page or 20)

    all_products = Product.objects.all()
    total_count = all_products.count()
    in_stock_count = all_products.filter(is_active=True, quantity__gt=low_threshold).count()
    low_stock_count = all_products.filter(
        is_active=True, quantity__gt=0, quantity__lte=low_threshold
    ).count()
    out_of_stock_count = all_products.filter(is_active=True, quantity__lte=0).count()

    qs, filters = _filter_products_queryset(
        request,
        all_products,
        low_threshold,
        allow_status_filter=True,
    )
    paginator = Paginator(qs, per_page)
    page_obj = paginator.get_page(request.GET.get('page'))
    _annotate_stock_status(page_obj.object_list, low_threshold)

    return render(request, 'products/manage_products.html', {
        'products': page_obj,
        'page_obj': page_obj,
        'categories': Category.objects.order_by('name'),
        'low_threshold': low_threshold,
        'total_count': total_count,
        'in_stock_count': in_stock_count,
        'low_stock_count': low_stock_count,
        'out_of_stock_count': out_of_stock_count,
        **filters,
    })


# ADMIN CSV EXPORT
@admin_required
def export_products_csv(request):
    low_threshold = ShopSettings.get().low_stock_alert
    qs, _ = _filter_products_queryset(
        request,
        Product.objects.all(),
        low_threshold,
        allow_status_filter=True,
    )

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="products_catalog.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'ID',
        'Name',
        'SKU',
        'Barcode',
        'Category',
        'Selling Price (TZS)',
        'Cost Price (TZS)',
        'Stock Quantity',
        'Unit',
        'Stock Status',
        'Active',
        'Updated At',
    ])
    for product in qs:
        writer.writerow([
            product.id,
            product.name,
            product.sku or '',
            product.barcode or '',
            product.category.name if product.category else '',
            product.price,
            product.cost_price if product.cost_price is not None else '',
            product.display_quantity,
            product.unit,
            product.get_stock_status(low_threshold).upper(),
            'Yes' if product.is_active else 'No',
            product.updated_at.strftime('%Y-%m-%d %H:%M'),
        ])
    return response


def _serialize_product_units(product):
    if not product or not product.pk:
        return []
    return [
        {
            'id': u.id,
            'name': u.name,
            'conversion_factor': format_decimal_clean(u.conversion_factor),
            'selling_price': str(u.selling_price),
            'calculated_selling_price': str(u.calculated_selling_price),
            'is_price_overridden': u.is_price_overridden,
            'is_active': u.is_active,
            'is_default': u.is_default,
        }
        for u in product.selling_units.all()
    ]


def _resolve_form_units(request, product=None):
    if request.method == 'POST':
        raw = (request.POST.get('selling_units_json') or '').strip()
        if raw:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return parsed
            except (TypeError, ValueError):
                pass
    return _serialize_product_units(product)


# CREATE
@cashier_or_admin_required
def add_product(request):
    is_admin = _is_admin_user(request.user)
    next_target = (request.POST.get('next') or request.GET.get('next') or '').strip()
    form = ProductForm(
        request.POST or None,
        request.FILES or None,
        include_cost_price=is_admin,
        user=request.user,
    )

    if form.is_valid():
        try:
            form.save()
            messages.success(request, 'Product added successfully.')
            if next_target == 'manage' and is_admin:
                return redirect('manage_products')
            return redirect('product_list')
        except (
            SuspiciousFileOperation,
            OSError,
            BotoCoreError,
            ClientError,
        ):
            logger.exception(
                'Product image upload failed for product name=%r',
                form.cleaned_data.get('name'),
            )
            form.add_error(
                'image',
                'The image could not be uploaded. Please verify the image '
                'and try again.',
            )

    return render(request, 'products/product_form.html', {
        'form': form,
        'is_edit': False,
        'is_admin': is_admin,
        'categories': Category.objects.order_by('name'),
        'next_target': next_target,
        'selling_unit_presets': SELLING_UNIT_PRESETS,
        'purchase_unit_suggestions': PURCHASE_UNIT_SUGGESTIONS,
        'existing_selling_units': _resolve_form_units(request),
    })


# UPDATE
@admin_required
def update_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(
        request.POST or None,
        request.FILES or None,
        instance=product,
        include_cost_price=True,
        user=request.user,
    )

    if form.is_valid():
        try:
            form.save()
            messages.success(request, f'"{product.name}" updated successfully.')
            return redirect('manage_products')
        except (
            SuspiciousFileOperation,
            OSError,
            BotoCoreError,
            ClientError,
        ):
            logger.exception(
                'Product image upload failed while updating product id=%s',
                pk,
            )
            form.add_error(
                'image',
                'The replacement image could not be uploaded. '
                'The existing product was not changed.',
            )

    return render(request, 'products/product_form.html', {
        'form': form,
        'product': product,
        'is_edit': True,
        'is_admin': True,
        'categories': Category.objects.order_by('name'),
        'next_target': 'manage',
        'selling_unit_presets': SELLING_UNIT_PRESETS,
        'purchase_unit_suggestions': PURCHASE_UNIT_SUGGESTIONS,
        'existing_selling_units': _resolve_form_units(request, product),
    })


# DELETE
@admin_required
@require_POST
def delete_product(request, pk):
    product = get_object_or_404(Product, pk=pk)

    try:
        product.delete()
        messages.success(request, f'"{product.name}" deleted.')
        # image deletion handled by signal in products/signals.py
    except ProtectedError:
        # Product has sales or order history — deactivate instead of delete
        product.is_active = False
        product.save(update_fields=['is_active'])
        messages.info(
            request,
            f'"{product.name}" has linked sales/orders and was deactivated instead of permanently deleted.',
        )

    return redirect('manage_products')
