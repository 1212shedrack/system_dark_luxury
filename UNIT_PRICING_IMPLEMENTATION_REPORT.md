# Automatic Purchase Cost, Selling Price, Unit Conversion & Profit Implementation Report

**Project:** System Dark Luxury (ShopOS)  
**Date:** 2026-12-17  
**Status:** Completed (All automated checks and 60 unit/integration tests passing)

---

## 1. Files Inspected

### Core Configuration & Environment
- `ecomm/settings.py`
- `.env`
- `supabase_rls.sql`
- `AUDIT_REPORT.md`

### Products
- `products/models.py`
- `products/forms.py`
- `products/views.py`
- `products/urls.py`
- `products/admin.py`
- `products/tests.py`
- `products/migrations/0003_product_allow_decimal_product_unit_alter_category_id_and_more.py`
- `products/migrations/0005_product_barcode_product_cost_price_product_sku.py`
- `products/templates/products/product_form.html`
- `products/templates/products/product_detail.html`
- `products/templates/products/manage_products.html`
- `products/templates/products/product_list.html`
- `products/static/products/css/form.css`
- `products/static/products/css/detail.css`

### POS
- `POS/models.py`
- `POS/views.py`
- `POS/urls.py`
- `POS/admin.py`
- `POS/tests.py`
- `POS/migrations/0002_alter_sale_created_at_alter_saleitem_quantity.py`
- `POS/templates/pos/screen.html`
- `POS/templates/pos/receipt.html`
- `POS/templates/pos/history.html`
- `POS/static/pos/js/pos.js`
- `POS/static/pos/css/screen.css`

### Inventory, Orders, Cart, Reports & Accounts
- `inventory/models.py`, `inventory/views.py`, `inventory/urls.py`, `inventory/signals.py`, `inventory/admin.py`, `inventory/tests.py`
- `inventory/migrations/0002_alter_stockmovement_created_at_and_more.py`
- `inventory/templates/inventory/overview.html`, `inventory/templates/inventory/log.html`
- `inventory/static/inventory/js/overview.js`, `inventory/static/inventory/css/inventory.css`
- `reports/views.py`, `reports/tests.py`, `reports/templates/reports/overview.html`
- `orders/models.py`, `orders/views.py`, `orders/tests.py`
- `cart/cart.py`, `cart/views.py`, `cart/tests.py`, `cart/templates/cart/cart_detail.html`
- `accounts/models.py`, `accounts/decorators.py`, `accounts/views.py`, `accounts/tests.py`, `accounts/templates/accounts/admin_dashboard.html`, `accounts/templates/accounts/cashier_dashboard.html`

---

## 2. Files Modified

- `products/models.py` — Extended `Product` (`carton` and `sack` unit choices, higher decimal precision on `quantity`/`price`/`cost_price`, `sync_selling_units()`, `get_active_selling_units()`, `get_pos_units_payload()`) and added `ProductUnit`.
- `products/forms.py` — Extended `ProductForm` with `purchase_quantity`, `purchase_unit`, `purchase_conversion_factor`, `total_purchase_cost`, `selling_units_json`, purchase-cost/unit validation, automatic unit pricing persistence, and role-safe cost/override enforcement.
- `products/views.py` — Passed unit presets, purchase unit suggestions, and serialized existing selling units to `add_product` and `update_product`; added selling-unit context to `product_detail`; prefetched `selling_units` in `_filter_products_queryset`.
- `products/admin.py` — Registered `ProductUnit` and `ProductUnitInline` under `ProductAdmin`.
- `products/templates/products/product_form.html` — Added the Purchase Cost & Unit Conversion panel, live base unit summary strip, and interactive Selling Units & Automatic Pricing table.
- `products/templates/products/product_detail.html` — Added the Configured Selling Units breakdown table (hiding buying cost and expected profit from non-admin users).
- `products/templates/products/manage_products.html` — Displayed base unit alongside prices and showed configured selling-unit counts.
- `products/static/products/css/form.css` — Styled purchase cost summary cards, unit pricing table, override badges, and responsive mobile layouts in the existing Dark Gold luxury palette.
- `products/static/products/css/detail.css` — Styled the selling-unit breakdown table on product detail pages.
- `products/tests.py` — Added `ProductUnitPricingTests` (4 tests).
- `POS/models.py` — Extended `Sale` (`total_cost`, `gross_profit`) and `SaleItem` (`selling_unit`, `unit_name`, `conversion_factor`, `base_quantity`, `unit_cost`, `base_unit_cost`, `total_cost`, `gross_profit`, plus `effective_base_quantity`, `display_unit`, `display_quantity`).
- `POS/views.py` — Updated `pos_screen`, `product_search`, `product_detail`, `process_sale`, and `refund_sale` to serve active selling units, compute line totals from selected unit prices, deduct stock by `quantity * conversion_factor`, record cost/profit snapshots atomically, and restore converted base quantities on refunds.
- `POS/templates/pos/screen.html` — Added unit picker modal (`#unit-modal`), embedded `pos-products-data` JSON payload, and updated product tiles with unit labels/badges.
- `POS/static/pos/js/pos.js` — Implemented multi-unit picker modal, per-line unit switcher in cart, stock checks aggregated across multiple selling units of the same product, and `selling_unit_id` submission to `/POS/process/`.
- `POS/static/pos/css/screen.css` — Styled the Dark Luxury unit picker modal, cart unit selector, and stock deduction preview.
- `POS/templates/pos/receipt.html` — Rendered sold unit name and clean quantity formatting on receipts.
- `POS/tests.py` — Added `POSUnitPricingAndCostingTests` (3 tests).
- `inventory/models.py` — Added `StockPurchase` model and added `purchase`, `unit_cost`, `total_cost` fields plus `'purchase'` movement type to `StockMovement`.
- `inventory/views.py` — Extended `restock_product` to accept optional purchase unit, conversion factor, and `total_cost` (updating Weighted Average Cost via `record_purchase`), and passed `recent_purchases` to `stock_overview`.
- `inventory/signals.py` — Updated `handle_sale_stock` refund fallback to restore `item.effective_base_quantity` atomically with `select_for_update()`.
- `inventory/admin.py` — Registered `StockPurchaseAdmin` and updated `StockMovementAdmin`.
- `inventory/templates/inventory/overview.html` — Displayed base unit, average cost, selling price per unit, and optional `total_cost` input in the restock form.
- `inventory/static/inventory/js/overview.js` — Updated `validateRestock` to allow decimal quantities (`> 0`).
- `inventory/tests.py` — Added `test_restock_with_purchase_cost_updates_weighted_average_cost`.
- `reports/views.py` — Aggregated `pos_cost`, `pos_gross_profit`, and base-quantity-weighted `top_products` and `category_data`.
- `reports/templates/reports/overview.html` — Surfaced POS Gross Profit and COGS summary card.
- `reports/tests.py` — Added `test_reports_aggregate_base_units_and_gross_profit`.

---

## 3. New Files Created

- `products/units.py` — Shared Decimal conversion, quantization, purchase-cost calculation (`calculate_purchase_metrics`), automatic unit pricing calculation (`calculate_unit_pricing`), preset selling unit definitions (`SELLING_UNIT_PRESETS`), and purchase unit suggestions (`PURCHASE_UNIT_SUGGESTIONS`).
- `products/static/products/js/unit_pricing.js` — Live client-side purchase cost calculator, automatic unit pricing generator, manual override tracker, reset-to-auto control, and JSON serialization.
- `inventory/services.py` — Atomic `compute_weighted_average_cost()` and `record_purchase()` service updating stock, WAC, `ProductUnit` costs, `StockPurchase`, and `StockMovement`.
- `products/migrations/0006_alter_product_cost_price_alter_product_price_and_more.py`
- `POS/migrations/0003_sale_gross_profit_sale_total_cost_and_more.py`
- `inventory/migrations/0003_stockmovement_total_cost_stockmovement_unit_cost_and_more.py`

---

## 4. Database Changes

All changes were implemented as additive or precision-expanding Django migrations compatible with both SQLite and PostgreSQL (Supabase):

1. **`products.Product`**:
   - `quantity`: `DecimalField(max_digits=12, decimal_places=3, default=0)`
   - `price`: `DecimalField(max_digits=12, decimal_places=2)`
   - `cost_price`: `DecimalField(max_digits=12, decimal_places=4, blank=True, null=True)`
   - `unit`: Added `'carton'` and `'sack'` choices.
2. **`products.ProductUnit`** (new table `products_productunit`):
   - `product` (FK -> `Product`, `related_name='selling_units'`)
   - `name` (`CharField(max_length=60)`), unique per product (`unique_product_unit_name`)
   - `conversion_factor` (`DecimalField(max_digits=12, decimal_places=6)`), check constraint `> 0`
   - `buying_cost` (`DecimalField(max_digits=12, decimal_places=4, null=True)`)
   - `calculated_selling_price` (`DecimalField(max_digits=12, decimal_places=2)`)
   - `selling_price` (`DecimalField(max_digits=12, decimal_places=2)`)
   - `is_price_overridden`, `is_active`, `is_default`, `sort_order`, `created_at`, `updated_at`
   - Index on `(product, is_active)` (`produnit_prod_active_idx`)
3. **`inventory.StockPurchase`** (new table `inventory_stockpurchase`):
   - `product` (FK -> `Product`, `related_name='purchases'`)
   - `purchase_quantity`, `purchase_unit`, `conversion_factor`, `base_quantity`, `total_cost`, `unit_cost_per_purchase_unit`, `unit_cost_per_base_unit`, `note`, `created_by`, `created_at`
   - Check constraints: `purchase_quantity > 0`, `conversion_factor > 0`, `total_cost >= 0`
4. **`inventory.StockMovement`**:
   - Added `'purchase'` choice to `movement_type`
   - Precision expanded to `max_digits=12, decimal_places=3` for `quantity`, `quantity_before`, `quantity_after`
   - Added `unit_cost`, `total_cost`, and `purchase` (nullable FK -> `StockPurchase`)
5. **`POS.Sale`**:
   - Added nullable `total_cost` (`DecimalField(max_digits=12, decimal_places=2)`) and `gross_profit` (`DecimalField(max_digits=12, decimal_places=2)`)
6. **`POS.SaleItem`**:
   - Added `selling_unit` (nullable FK -> `ProductUnit`, `SET_NULL`), `unit_name`, `conversion_factor`, `base_quantity`, `unit_cost`, `base_unit_cost`, `total_cost`, `gross_profit`
   - Data backfill migration (`backfill_sale_items`) populates `base_quantity` and `unit_name` on existing historical `SaleItem` rows without altering existing prices or totals.

---

## 5. Migration Status

- `.\venv\Scripts\python.exe manage.py check` → `System check identified no issues (0 silenced).`
- `.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run` → `No changes detected`
- `.\venv\Scripts\python.exe manage.py migrate` → Applied all 3 new migrations cleanly to local SQLite (`db.sqlite3`).
- **Note:** Production Supabase PostgreSQL migrations were not run because `.env` is configured with `DJANGO_ENV=development` and production deployment requires authorization. When deploying to Supabase, run `manage.py migrate` and re-run `supabase_rls.sql` so RLS is enabled on the two new tables (`products_productunit`, `inventory_stockpurchase`).

---

## 6. Automatic Pricing Implementation

- **Purchase Cost Formula:**  
  `Total Purchased Base Units = Purchase Quantity × Purchase Conversion Factor`  
  `Buying Price per Base Unit = Total Purchase Cost / Total Purchased Base Units`
- **Unit Pricing Formulas (`products/units.py` & `products/static/products/js/unit_pricing.js`):**  
  - `Calculated Selling Price = Base Selling Price × Unit Conversion Factor`
  - `Unit Buying Cost = Base Buying Cost × Unit Conversion Factor`
  - `Expected Profit = Unit Selling Price − Unit Buying Cost`
- **Manual Overrides & Reset:**  
  - Admin users can edit any unit's selling price directly; it is tagged `Manual Override`.
  - Changing the base selling price recalculates only units where `is_price_overridden=False`.
  - A reset button restores automatic calculation (`is_price_overridden=False`).
  - Cashiers cannot view `cost_price` / `total_purchase_cost` or force manual price overrides (enforced both in template/JS and server-side in `ProductForm`).
- **Multi-Category Presets:** Built-in presets cover `kg`/`g`, `ltr`/`ml`, `piece`, `dozen`, `carton`, `box`, `pkt`, `bottle`, and `sack`, plus custom unit rows.

---

## 7. POS Integration Status

- `POS/views.py` (`pos_screen`, `product_search`, `product_detail`) exposes active `ProductUnit` rows (`units` array) alongside product metadata, falling back seamlessly to a `1 <base_unit>` option for legacy products without configured units.
- `POS/templates/pos/screen.html` and `POS/static/pos/js/pos.js` present a unit-selection modal for multi-unit products, allow switching units inline in the cart, automatically populate unit selling prices, compute line totals and cart totals, and validate cumulative base-unit stock usage across multiple units of the same product in the same cart.
- `process_sale` runs inside `transaction.atomic()` with `select_for_update()`, resolves `ProductUnit` prices server-side (never trusting client prices), deducts `quantity * conversion_factor` from `Product.quantity`, preserves existing payment methods (`cash`, `mobile_money`, `card`) and receipt/change workflows, and saves historical price/cost/profit snapshots on `Sale` and `SaleItem`.
- `refund_sale` restores `item.effective_base_quantity` atomically.

---

## 8. Inventory Integration Status

- Inventory continues to be maintained strictly in the configured base unit (`Product.quantity`).
- Weighted Average Cost (WAC) implemented in `inventory/services.py`:
  `New WAC = ((Current Qty × Current Cost) + New Purchase Cost) / (Current Qty + Added Base Qty)`
- `restock_product` in `inventory/views.py` supports restocking with or without a new purchase cost; when `total_cost` is provided, it creates a `StockPurchase` record, updates WAC, recalculates all `ProductUnit` buying costs, and records `StockMovement` with cost metadata.
- Completed sales preserve historical `base_unit_cost`, `unit_cost`, `total_cost`, and `gross_profit` snapshots even when subsequent purchases arrive at different costs.

---

## 9. Testing Results

All automated Django system checks, migration drift checks, and test suites passed after the final edits:

1. `.\venv\Scripts\python.exe manage.py check` → **0 issues**
2. `.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run` → **No changes detected**
3. `.\venv\Scripts\python.exe manage.py test products POS inventory reports -v 2` → **40 tests passed** (`OK`, 0 failures, 0 skipped), covering:
   - Sugar TSh 3,000/kg purchase & TSh 3,500/kg selling price with automatic `1 kg`, `750 g`, `500 g`, `250 g`, `100 g` selling prices, buying costs, and expected profits
   - POS sales of `1 × 250 g` (TSh 875, -0.250 kg) and `2 × 250 g` (TSh 1,750, -0.500 kg), cost/profit snapshots, receipt rendering, and converted-unit refunds
   - Base selling price updates preserving manual overrides and resetting overrides to auto
   - Litre/millilitre (`ltr`/`ml`) and `piece`/`carton` conversions
   - Multi-batch purchases at different costs (WAC updates + historical sale snapshot preservation)
   - Legacy products without `ProductUnit` configurations
   - Cashier vs. Admin cost/override permissions
   - Gross profit and base-quantity reporting
4. `.\venv\Scripts\python.exe manage.py test accounts cart orders -v 2` → **20 tests passed** (`OK`, 0 failures, 0 skipped)

**Total:** **60 / 60 tests passing**.

---

## 10. Remaining Issues / Notes

- **Live Browser Interactive QA:** Automated tests verified backend endpoints, HTML template rendering, permissions, calculations, and database state; interactive visual inspection in a live desktop/mobile browser (clicking through `/add/`, `/update/<pk>/`, `/POS/screen/`, and `/inventory/`) was not separately executed.
- **Online Storefront (`cart` / `orders`):** Per the strict scope boundaries, online customer cart/order flows were preserved untouched in single base-unit mode; multi-unit selection was integrated into Product Management, POS, Inventory, and Reports as requested.
- **Production Deployment:** Local SQLite (`db.sqlite3`) is migrated and ready. Before deploying to Render/Vercel + Supabase, run `manage.py migrate` against the production PostgreSQL database and execute `supabase_rls.sql` so RLS is enabled on `products_productunit` and `inventory_stockpurchase`.
