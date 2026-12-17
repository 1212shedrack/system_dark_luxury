from django.contrib import admin

from products.models import Category, Product, ProductUnit


class ProductUnitInline(admin.TabularInline):
    model = ProductUnit
    extra = 0
    readonly_fields = ('calculated_selling_price', 'buying_cost')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'unit', 'quantity', 'price', 'cost_price', 'is_active')
    list_filter = ('unit', 'is_active', 'category')
    search_fields = ('name', 'sku', 'barcode')
    inlines = [ProductUnitInline]


admin.site.register(Category)
admin.site.register(ProductUnit)
