from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.db.models import ProtectedError
from django.core.exceptions import SuspiciousFileOperation
from botocore.exceptions import BotoCoreError, ClientError
from accounts.decorators import admin_required, cashier_or_admin_required
from .models import Product
from .forms import ProductForm
import logging

logger = logging.getLogger(__name__)


# VIEW PRODUCTS (ALL USERS)
def product_list(request):
    products = Product.objects.filter(is_active=True)
    return render(request, 'products/product_list.html',
                  {'products': products})


# ADMIN PANEL
@admin_required
def manage_products(request):
    products = Product.objects.all()
    return render(request, 'products/manage_products.html',
                  {'products': products})


# CREATE
@cashier_or_admin_required
def add_product(request):
    form = ProductForm(request.POST or None, request.FILES or None)

    if form.is_valid():
        try:
            form.save()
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

    return render(request, 'products/product_form.html', {'form': form})


# UPDATE
@admin_required
def update_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None,
                       request.FILES or None, instance=product)

    if form.is_valid():
        try:
            form.save()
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

    return render(request, 'products/product_form.html', {'form': form})


# DELETE
@admin_required
@require_POST
def delete_product(request, pk):
    product = get_object_or_404(Product, pk=pk)

    try:
        product.delete()
        # image deletion handled by signal in products/signals.py
    except ProtectedError:
        # Product has sales history — deactivate instead of delete
        product.is_active = False
        product.save()

    return redirect('manage_products')
