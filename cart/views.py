from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from products.models import Product
from .cart import Cart


def cart_add(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id, is_active=True)

    if product.quantity <= 0:
        messages.warning(request, f'"{product.name}" is currently out of stock.')
        return redirect(request.META.get('HTTP_REFERER') or 'product_list')

    current_qty = cart.cart.get(str(product.id), {}).get('quantity', 0)
    if current_qty + 1 > product.quantity:
        messages.warning(
            request,
            f'Only {product.display_quantity} {product.unit} available for "{product.name}".',
        )
        return redirect(request.META.get('HTTP_REFERER') or 'product_list')

    cart.add(product=product)

    return redirect(request.META.get('HTTP_REFERER') or 'product_list')


def cart_detail(request):
    cart = Cart(request)
    return render(request, 'cart/cart_detail.html', {'cart': cart})


@require_POST
def cart_remove(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)

    cart.remove(product)
    return redirect('cart:cart_detail')


@require_POST
def cart_update(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)

    try:
        quantity = int(request.POST.get('quantity', 0))
    except (TypeError, ValueError):
        return redirect('cart:cart_detail')

    if quantity <= 0:
        cart.remove(product)
    else:
        if quantity > product.quantity and product.quantity > 0:
            quantity = int(product.quantity) or 1
            messages.warning(
                request,
                f'Quantity adjusted to available stock ({product.display_quantity}) for "{product.name}".',
            )
        cart.update(product, quantity)

    return redirect('cart:cart_detail')
