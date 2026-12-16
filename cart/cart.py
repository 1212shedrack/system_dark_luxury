from decimal import Decimal
from products.models import Product


class Cart:
    def __init__(self, request):
        self.session = request.session
        cart = self.session.get('cart')

        if cart is None:
            cart = self.session['cart'] = {}

        self.cart = cart

    def add(self, product, quantity=1):
        product_id = str(product.id)

        if product_id not in self.cart:
            self.cart[product_id] = {
                'quantity': 0,
                'price': str(product.price),
            }

        self.cart[product_id]['quantity'] += quantity
        self.save()

    def update(self, product, quantity):
        product_id = str(product.id)

        if product_id in self.cart:
            self.cart[product_id]['quantity'] = quantity
            self.save()

    def remove(self, product):
        product_id = str(product.id)

        if product_id in self.cart:
            del self.cart[product_id]
            self.save()

    def save(self):
        self.session.modified = True

    def __iter__(self):
        product_ids = list(self.cart.keys())
        products = Product.objects.select_related('category').filter(id__in=product_ids)
        product_map = {str(product.id): product for product in products}

        stale_ids = [pid for pid in product_ids if pid not in product_map]
        if stale_ids:
            for pid in stale_ids:
                del self.cart[pid]
            self.save()

        for pid, item in self.cart.items():
            product = product_map.get(pid)
            if not product:
                continue
            price = Decimal(item['price'])
            yield {
                'quantity': item['quantity'],
                'price': price,
                'total_price': price * item['quantity'],
                'product': product,
            }

    def get_total_price(self):
        return sum(
            Decimal(item['price']) * item['quantity']
            for item in self.cart.values()
        )

    def __len__(self):
        return sum(item['quantity'] for item in self.cart.values())

    def clear(self):
        if 'cart' in self.session:
            del self.session['cart']
            self.save()
