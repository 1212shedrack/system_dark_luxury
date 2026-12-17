from django.contrib import admin
from .models import StockMovement, StockPurchase


@admin.register(StockPurchase)
class StockPurchaseAdmin(admin.ModelAdmin):
    list_display = (
        'product',
        'purchase_quantity',
        'purchase_unit',
        'conversion_factor',
        'base_quantity',
        'total_cost',
        'unit_cost_per_base_unit',
        'created_at',
    )
    list_filter = ('created_at',)
    search_fields = ('product__name', 'purchase_unit', 'note')
    readonly_fields = ('created_at',)


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ('product', 'movement_type',
                    'quantity', 'quantity_before',
                    'quantity_after', 'unit_cost',
                    'reference', 'created_at')
    list_filter = ('movement_type', 'created_at')
    search_fields = ('product__name', 'reference')
    readonly_fields = ('created_at',)
