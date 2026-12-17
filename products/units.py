from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MONEY_QUANT = Decimal('0.01')
COST_QUANT = Decimal('0.0001')
QTY_QUANT = Decimal('0.001')
FACTOR_QUANT = Decimal('0.000001')

MEASUREMENT_CATEGORIES = {
    'kg': 'weight',
    'g': 'weight',
    'ltr': 'volume',
    'ml': 'volume',
    'piece': 'count',
    'pkt': 'count',
    'box': 'count',
    'dozen': 'count',
    'bottle': 'count',
    'carton': 'count',
    'sack': 'count',
}

SELLING_UNIT_PRESETS = {
    'kg': [
        {'name': '1 kg', 'conversion_factor': '1', 'is_default': True},
        {'name': '750 g', 'conversion_factor': '0.75', 'is_default': False},
        {'name': '500 g', 'conversion_factor': '0.5', 'is_default': False},
        {'name': '250 g', 'conversion_factor': '0.25', 'is_default': False},
        {'name': '100 g', 'conversion_factor': '0.1', 'is_default': False},
    ],
    'g': [
        {'name': '1 kg', 'conversion_factor': '1000', 'is_default': False},
        {'name': '500 g', 'conversion_factor': '500', 'is_default': False},
        {'name': '250 g', 'conversion_factor': '250', 'is_default': False},
        {'name': '100 g', 'conversion_factor': '100', 'is_default': False},
        {'name': '1 g', 'conversion_factor': '1', 'is_default': True},
    ],
    'ltr': [
        {'name': '1 ltr', 'conversion_factor': '1', 'is_default': True},
        {'name': '500 ml', 'conversion_factor': '0.5', 'is_default': False},
        {'name': '250 ml', 'conversion_factor': '0.25', 'is_default': False},
        {'name': '100 ml', 'conversion_factor': '0.1', 'is_default': False},
    ],
    'ml': [
        {'name': '1 ltr', 'conversion_factor': '1000', 'is_default': False},
        {'name': '500 ml', 'conversion_factor': '500', 'is_default': False},
        {'name': '250 ml', 'conversion_factor': '250', 'is_default': False},
        {'name': '100 ml', 'conversion_factor': '100', 'is_default': False},
        {'name': '1 ml', 'conversion_factor': '1', 'is_default': True},
    ],
    'piece': [
        {'name': '1 piece', 'conversion_factor': '1', 'is_default': True},
        {'name': 'Dozen (12)', 'conversion_factor': '12', 'is_default': False},
    ],
    'dozen': [
        {'name': '1 dozen', 'conversion_factor': '1', 'is_default': True},
        {'name': 'Half dozen', 'conversion_factor': '0.5', 'is_default': False},
    ],
    'carton': [
        {'name': '1 carton', 'conversion_factor': '1', 'is_default': True},
        {'name': 'Half carton', 'conversion_factor': '0.5', 'is_default': False},
    ],
    'box': [
        {'name': '1 box', 'conversion_factor': '1', 'is_default': True},
        {'name': 'Half box', 'conversion_factor': '0.5', 'is_default': False},
    ],
    'pkt': [
        {'name': '1 pkt', 'conversion_factor': '1', 'is_default': True},
    ],
    'bottle': [
        {'name': '1 bottle', 'conversion_factor': '1', 'is_default': True},
    ],
    'sack': [
        {'name': '1 sack', 'conversion_factor': '1', 'is_default': True},
        {'name': 'Half sack', 'conversion_factor': '0.5', 'is_default': False},
    ],
}

PURCHASE_UNIT_SUGGESTIONS = {
    'kg': [
        {'label': 'Kilogram (kg)', 'value': 'kg', 'factor': '1'},
        {'label': 'Sack (1 kg eq.)', 'value': 'Sack', 'factor': '1'},
        {'label': 'Sack (50 kg)', 'value': 'Sack (50 kg)', 'factor': '50'},
        {'label': 'Sack (25 kg)', 'value': 'Sack (25 kg)', 'factor': '25'},
        {'label': 'Gram (g)', 'value': 'g', 'factor': '0.001'},
    ],
    'g': [
        {'label': 'Gram (g)', 'value': 'g', 'factor': '1'},
        {'label': 'Kilogram (kg)', 'value': 'kg', 'factor': '1000'},
    ],
    'ltr': [
        {'label': 'Litre (ltr)', 'value': 'ltr', 'factor': '1'},
        {'label': 'Jerrycan (20 ltr)', 'value': 'Jerrycan (20 ltr)', 'factor': '20'},
        {'label': 'Jerrycan (5 ltr)', 'value': 'Jerrycan (5 ltr)', 'factor': '5'},
        {'label': 'Carton (12 ltr)', 'value': 'Carton', 'factor': '12'},
        {'label': 'Millilitre (ml)', 'value': 'ml', 'factor': '0.001'},
    ],
    'ml': [
        {'label': 'Millilitre (ml)', 'value': 'ml', 'factor': '1'},
        {'label': 'Litre (ltr)', 'value': 'ltr', 'factor': '1000'},
    ],
    'piece': [
        {'label': 'Piece', 'value': 'piece', 'factor': '1'},
        {'label': 'Dozen (12 pcs)', 'value': 'Dozen', 'factor': '12'},
        {'label': 'Carton (24 pcs)', 'value': 'Carton', 'factor': '24'},
        {'label': 'Box (12 pcs)', 'value': 'Box', 'factor': '12'},
    ],
    'carton': [
        {'label': 'Carton', 'value': 'Carton', 'factor': '1'},
    ],
    'box': [
        {'label': 'Box', 'value': 'Box', 'factor': '1'},
        {'label': 'Carton', 'value': 'Carton', 'factor': '1'},
    ],
    'dozen': [
        {'label': 'Dozen', 'value': 'Dozen', 'factor': '1'},
    ],
    'bottle': [
        {'label': 'Bottle', 'value': 'Bottle', 'factor': '1'},
        {'label': 'Carton (12)', 'value': 'Carton', 'factor': '12'},
        {'label': 'Carton (24)', 'value': 'Carton', 'factor': '24'},
    ],
    'pkt': [
        {'label': 'Packet', 'value': 'Packet', 'factor': '1'},
        {'label': 'Box (12)', 'value': 'Box', 'factor': '12'},
        {'label': 'Carton (24)', 'value': 'Carton', 'factor': '24'},
    ],
    'sack': [
        {'label': 'Sack', 'value': 'Sack', 'factor': '1'},
    ],
}


def to_decimal(value, default=None):
    if value is None or value == '':
        return default
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, TypeError, ValueError):
        return default


def quantize_money(val):
    if val is None:
        return None
    return val.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def quantize_cost(val):
    if val is None:
        return None
    return val.quantize(COST_QUANT, rounding=ROUND_HALF_UP)


def quantize_qty(val):
    if val is None:
        return None
    return val.quantize(QTY_QUANT, rounding=ROUND_HALF_UP)


def format_decimal_clean(val):
    if val is None:
        return '0'
    txt = format(val.normalize(), 'f')
    if '.' in txt:
        txt = txt.rstrip('0').rstrip('.')
    return txt or '0'


def calculate_purchase_metrics(purchase_quantity, conversion_factor, total_purchase_cost):
    qty = to_decimal(purchase_quantity)
    factor = to_decimal(conversion_factor, Decimal('1'))
    cost = to_decimal(total_purchase_cost)
    if qty is None or qty <= 0 or factor is None or factor <= 0 or cost is None or cost < 0:
        raise ValueError('Purchase quantity, conversion factor, and total cost must be valid positive values.')
    total_base_units = quantize_qty(qty * factor)
    if total_base_units <= 0:
        raise ValueError('Total purchased base units must be greater than zero.')
    cost_per_purchase = quantize_cost(cost / qty)
    cost_per_base = quantize_cost(cost / total_base_units)
    return total_base_units, cost_per_base, cost_per_purchase


def calculate_unit_pricing(
    base_selling_price,
    base_buying_cost,
    conversion_factor,
    override_price=None,
    is_price_overridden=False,
):
    base_price_dec = to_decimal(base_selling_price, Decimal('0'))
    factor_dec = to_decimal(conversion_factor)
    if factor_dec is None or factor_dec <= 0:
        raise ValueError('Conversion factor must be greater than zero.')

    calc_selling = quantize_money(base_price_dec * factor_dec)
    if is_price_overridden and override_price is not None:
        eff_selling = quantize_money(to_decimal(override_price, calc_selling))
        if eff_selling is None or eff_selling < 0:
            raise ValueError('Unit selling price cannot be negative.')
    else:
        eff_selling = calc_selling
        is_price_overridden = False

    base_cost_dec = to_decimal(base_buying_cost)
    if base_cost_dec is not None:
        unit_cost = quantize_cost(base_cost_dec * factor_dec)
        profit = quantize_money(eff_selling - unit_cost)
    else:
        unit_cost = None
        profit = None

    return {
        'calculated_selling_price': calc_selling,
        'selling_price': eff_selling,
        'buying_cost': unit_cost,
        'expected_profit': profit,
        'is_price_overridden': is_price_overridden,
    }
