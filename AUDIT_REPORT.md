# System Dark Luxury (ShopOS) — Complete Technical Audit, Architecture Documentation & Supabase Integration Plan

**Project Path:** `C:\Users\SHEDRACK\OneDrive\Desktop\system_dark_luxury`  
**Repository:** `https://github.com/1212shedrack/system_dark_luxury.git`  
**Audit Date:** 2026-12-09  
**Audit Mode:** Read-Only Source Inspection (no existing source files or database records were modified)

---

## Table of Contents

1. [Document 1: Complete System Architecture Documentation](#document-1-complete-system-architecture-documentation)
   - [1.1 Executive Summary](#11-executive-summary)
   - [1.2 Project Overview & Directory Structure](#12-project-overview--directory-structure)
   - [1.3 Technology Stack & External Dependencies](#13-technology-stack--external-dependencies)
   - [1.4 System Components & Functionality Matrix](#14-system-components--functionality-matrix)
   - [1.5 Backend Architecture](#15-backend-architecture)
   - [1.6 Frontend Architecture](#16-frontend-architecture)
   - [1.7 Database Architecture & Entity Relationship Diagram (ERD)](#17-database-architecture--entity-relationship-diagram-erd)
   - [1.8 System Architecture & Workflow Diagrams](#18-system-architecture--workflow-diagrams)
   - [1.9 Security Audit](#19-security-audit)
2. [Document 2: Supabase Integration Technical Guide](#document-2-supabase-integration-technical-guide)
   - [2.1 Current Database Assessment](#21-current-database-assessment)
   - [2.2 Recommended Supabase Architecture](#22-recommended-supabase-architecture)
   - [2.3 Supabase Project Setup Guide](#23-supabase-project-setup-guide)
   - [2.4 Django Configuration Modifications](#24-django-configuration-modifications)
   - [2.5 Database Migration & Existing Data Transfer](#25-database-migration--existing-data-transfer)
   - [2.6 Evaluation of Additional Supabase Services](#26-evaluation-of-additional-supabase-services)
   - [2.7 Testing & Validation Plan](#27-testing--validation-plan)
   - [2.8 Production Deployment Guide (Render.com + Supabase)](#28-production-deployment-guide-rendercom--supabase)
3. [Document 3: System Implementation Roadmap](#document-3-system-implementation-roadmap)
   - [3.1 Current System Status](#31-current-system-status)
   - [3.2 Missing Functionality](#32-missing-functionality)
   - [3.3 Technical & Security Weaknesses](#33-technical--security-weaknesses)
   - [3.4 Database Improvements](#34-database-improvements)
   - [3.5 Phased Implementation Roadmap](#35-phased-implementation-roadmap)

---

# Document 1: Complete System Architecture Documentation

## 1.1 Executive Summary

**System Dark Luxury** (branded in templates and settings as **ShopOS**) is a monolithic Django web application combining an online storefront (e-commerce catalog, session-based shopping cart, and customer order placement) with an internal business operations suite (in-store Point of Sale terminal, receipt printing, inventory stock tracking, cashier/customer administration, and sales reporting).

### Key Audit Findings at a Glance

- **Runtime & Stack:** Built on **Django 6.1.4** (installed in `venv`), **Python 3.12**, **SQLite (`db.sqlite3`)**, **WhiteNoise 6.12.0**, **Gunicorn 27.0.1**, and **Pillow 13.0.0**. `requirements.txt` already includes `psycopg2-binary` (`2.9.13`) and `dj-database-url` (`3.1.2`), and `ecomm/settings.py` references `system-dark-luxury.onrender.com` alongside `Procfile` and `build.sh` for Render.com deployment.
- **Modular Structure:** Consists of 7 Django apps (`accounts`, `products`, `cart`, `orders`, `POS`, `inventory`, `reports`) under the `ecomm` project configuration.
- **Database State:** Contains **11 custom Django models** mapped to **11 application tables** plus **9 Django built-in/M2M tables** in `db.sqlite3`, with live sample/seed records (7 users, 5 products, 3 categories, 7 POS sales, 2 orders, 10 stock movements, 1 shop settings row) and 30 applied migrations.
- **Critical Gaps & Bugs Discovered:**
  1. **Missing Authorization on Admin/Inventory/Reports/Product Views:** Several sensitive endpoints (`products.views.manage_products`, `add_product`, `update_product`, `delete_product`, `inventory.views.*`, `reports.views.*`, `accounts.views.admin_dashboard`, `cashier_dashboard`) lack role enforcement—some product CRUD views lack `@login_required` completely.
  2. **Disabled Cart Sync Signal:** `accounts/apps.py` defines `def ready(self):` at module scope outside `AccountsConfig`, preventing `accounts/signals.py` (`save_session_cart_to_db`) from registering.
  3. **Broken Password Reset Flow:** `accounts/views.py` builds `/accounts/reset-password/...` (while `accounts/urls.py` is mounted at root `/reset-password/...`), renders a non-existent `accounts/reset_password.html` template, and `accounts/templates/accounts/forgot_password.html` actually contains the set-new-password form instead of the email/username request form.
  4. **Inventory & Revenue Calculation Bugs:**
     - `inventory/signals.py` (`handle_order_stock`) increments product stock whenever an order changes to `'cancelled'`, even if the order was `'pending'` and never had stock deducted.
     - `accounts/views.py` and `reports/views.py` aggregate order revenue using `Sum('order_items__price')` instead of multiplying `price * quantity`, under-reporting multi-quantity order revenue.
     - `reports/views.py` calculates `total_stock_value` as `Sum('price')` rather than `Sum(F('price') * F('quantity'))`, and `top_products` sums `unit_price` instead of `unit_price * quantity`.
  5. **Migration Drift:** Running `python manage.py makemigrations --check --dry-run` detects an unmigrated alteration on `products.Category.id` (`AutoField` in `products/migrations/0003_*` vs default `BigAutoField` in Django 6.1.4).
  6. **Zero Automated Tests:** All `tests.py` files across the 7 apps are empty stubs.

---

## 1.2 Project Overview & Directory Structure

### Complete Directory Tree

```text
system_dark_luxury/
├── .git/                                      # Git repository metadata (origin -> 1212shedrack/system_dark_luxury)
├── .gitignore                                 # Ignores *.pyc, __pycache__/, .env, venv/, .venv/, staticfiles/
├── build.sh                                   # Render build script: pip install, collectstatic, migrate
├── db.sqlite3                                 # Active SQLite database (tracked in git; contains live/dev data)
├── manage.py                                  # Django CLI entry point (DJANGO_SETTINGS_MODULE=ecomm.settings)
├── Procfile                                   # Process file: web: gunicorn ecomm.wsgi:application
├── README.md                                  # Project overview and phased development narrative
├── requirements.txt                           # Unpinned dependencies: django, gunicorn, whitenoise, pillow, psycopg2-binary, dj-database-url
├── venv/                                      # Local Windows Python 3.12 virtual environment
├── media/                                     # Local user-uploaded media root (MEDIA_ROOT)
│   └── products/                              # Uploaded product images (4 image files present)
├── ecomm/                                     # Django project configuration package
│   ├── __init__.py
│   ├── asgi.py                                # Standard ASGI entry point
│   ├── settings.py                            # Project settings (SQLite, custom user, auth backends, WhiteNoise)
│   ├── urls.py                                # Root URL router
│   └── wsgi.py                                # WSGI entry point used by Gunicorn
├── accounts/                                  # Auth, RBAC, dashboards, cashier/customer management, shop settings
│   ├── migrations/                            # 0001_initial through 0004_shopsettings_...
│   ├── static/accounts/{css,js}/              # Dashboard, login, register, manage, settings CSS & Chart.js scripts
│   ├── templates/accounts/                    # 14 HTML templates (dashboards, login, register, cashiers, customers, settings)
│   ├── admin.py                               # Registers User (ShopSettings not registered)
│   ├── apps.py                                # AccountsConfig (bug: ready() is outside class scope)
│   ├── backends.py                            # EmailBackend, StaffNumberBackend, UsernameBackend
│   ├── context_processors.py                  # Injects shop_settings into all templates
│   ├── form.py                                # CustomerRegisterForm (note singular filename: form.py)
│   ├── mixins.py                              # CashierOrAdminMixin for CBVs
│   ├── models.py                              # User (AbstractUser), ShopSettings (singleton pk=1)
│   ├── signals.py                             # save_session_cart_to_db (unregistered due to apps.py bug)
│   ├── tests.py                               # Empty
│   ├── urls.py                                # Auth, dashboards, cashiers, customers, settings routes
│   └── views.py                               # 741 lines covering auth, dashboards, user management, settings
├── products/                                  # Product & category catalog + admin CRUD
│   ├── img/default.jpg                        # Stray default image (not in products/static/, causes 404)
│   ├── Skapica*.png                           # 3 stray PNG images in app root (outside media/ & static/)
│   ├── migrations/                            # 0001_initial through 0003_product_allow_decimal_product_unit_...
│   ├── static/products/{css,js}/              # form.css, list.css, manage.css, script.js
│   ├── templates/products/                    # product_list.html, manage_products.html, product_form.html
│   ├── admin.py                               # Registers Product, Category
│   ├── apps.py                                # ProductsConfig (imports products.signals in ready())
│   ├── forms.py                               # ProductForm (auto-creates Category from text input)
│   ├── models.py                              # Category, Product
│   ├── signals.py                             # Deletes product image files on delete/update
│   ├── tests.py                               # Empty
│   ├── urls.py                                # /products/, /manage/, /add/, /update/<pk>/, /delete/<pk>/
│   └── views.py                               # Public list + unprotected CRUD views
├── cart/                                      # Session shopping cart + unused DB cart models
│   ├── migrations/                            # 0001_initial
│   ├── static/cart/{css,js}/                  # cart.css, cart.js
│   ├── templates/cart/cart_detail.html        # Cart view & Place Order trigger
│   ├── admin.py                               # Empty
│   ├── apps.py                                # CartConfig
│   ├── cart.py                                # Session-based Cart helper class
│   ├── context_processors.py                  # Injects cart_total item count
│   ├── models.py                              # Cart, CartItem (currently unused by views)
│   ├── tests.py                               # Empty
│   ├── urls.py                                # app_name='cart'
│   └── views.py                               # cart_detail, cart_add, cart_remove, cart_update
├── orders/                                    # Online order placement & status workflow
│   ├── migrations/                            # 0001_initial, 0002_alter_order_status
│   ├── templates/orders/                      # order_summary, order_confirmation, customer_order_list, order_list, order_detail
│   ├── admin.py                               # Empty
│   ├── apps.py                                # OrdersConfig
│   ├── models.py                              # Order, OrderItem
│   ├── tests.py                               # Empty
│   ├── urls.py                                # app_name='order' (mounted with namespace='orders')
│   └── views.py                               # Customer FBVs + Cashier/Admin CBVs (OrderListView, OrderDetailView)
├── POS/                                       # Point of Sale terminal, receipts, refunds, AJAX search
│   ├── migrations/                            # 0001_initial
│   ├── static/pos/{css,js}/                   # screen.css, history.css, receipt.css, pos.js
│   ├── templates/pos/                         # screen.html, history.html, receipt.html
│   ├── admin.py                               # SaleAdmin with SaleItemInline, SaleItemAdmin
│   ├── apps.py                                # PosConfig
│   ├── decorators.py                          # cashier_or_admin_required
│   ├── models.py                              # Sale, SaleItem
│   ├── tests.py                               # Empty
│   ├── urls.py                                # app_name='pos' (mounted at POS/ with namespace='POS')
│   └── views.py                               # pos_screen, process_sale, receipt, sale_history, refund_sale, AJAX endpoints
├── inventory/                                 # Stock level overview, restocking, and audit ledger
│   ├── migrations/                            # 0001_initial
│   ├── static/inventory/{css,js}/             # inventory.css, overview.js, log.js
│   ├── templates/inventory/                   # overview.html, log.html
│   ├── admin.py                               # StockMovementAdmin
│   ├── apps.py                                # InventoryConfig (imports inventory.signals)
│   ├── models.py                              # StockMovement
│   ├── signals.py                             # Post-save signals on Sale (refund fallback) and Order (confirm/cancel)
│   ├── tests.py                               # Empty
│   ├── urls.py                                # app_name='inventory'
│   └── views.py                               # stock_overview, stock_log, restock_product
└── reports/                                   # Business analytics & CSV export
    ├── migrations/                            # __init__.py only (no models)
    ├── static/reports/{css,js}/               # reports.css, reports.js
    ├── templates/reports/overview.html        # Multi-chart analytics report & CSV download
    ├── admin.py                               # Empty
    ├── apps.py                                # ReportsConfig
    ├── models.py                              # Empty
    ├── tests.py                               # Empty
    ├── urls.py                                # app_name='reports'
    └── views.py                               # report_overview, export_csv
```

> [!NOTE]
> The directory `static/` referenced in `ecomm/settings.py` (`STATICFILES_DIRS = [BASE_DIR / 'static']`) does **not** exist on disk, causing Django system check warning `staticfiles.W004`. Also, `staticfiles/` (the `collectstatic` output directory) is not present locally and is ignored by `.gitignore`.

---

## 1.3 Technology Stack & External Dependencies

### Python Packages (`requirements.txt` & Virtual Environment)

| Package | `requirements.txt` | Installed in `venv` | Purpose & Actual Usage |
| :--- | :--- | :--- | :--- |
| `django` | Listed (unpinned) | `6.1.4` | Core web framework, ORM, templates, auth, sessions, admin, migrations |
| `gunicorn` | Listed (unpinned) | `27.0.1` | Production WSGI HTTP server invoked by `Procfile` (`ecomm.wsgi:application`) |
| `whitenoise` | Listed (unpinned) | `6.12.0` | Serves compressed static assets directly from Django (`WhiteNoiseMiddleware`, `CompressedManifestStaticFilesStorage`) |
| `pillow` | Listed (unpinned) | `13.0.0` | Image processing dependency required by Django `ImageField` (`Product.image`, `ShopSettings.logo`) |
| `psycopg2-binary` | Listed (unpinned) | `2.9.13` | PostgreSQL DB driver — **installed and listed, not yet configured in `settings.py`** |
| `dj-database-url` | Listed (unpinned) | `3.1.2` | Parses `DATABASE_URL` env var — **installed and listed, not yet imported in `settings.py`** |
| `asgiref` | Transitive | `3.13.0` | Django ASGI support dependency |
| `sqlparse` | Transitive | `0.6.1` | Django SQL parsing dependency |
| `tzdata` | Transitive | `2026.6` | Windows timezone database for `USE_TZ = True` |

### Frontend External Libraries (CDN-Loaded)

| Library / Asset | Version / Source | Used In |
| :--- | :--- | :--- |
| **Font Awesome** | `6.5.0` (`cdnjs.cloudflare.com`) | `dashboard_base.html`, `cashier_list.html`, `cashier_form.html`, `cashier_reset_password.html`, `customer_list.html`, `customer_detail.html`, `settings.html`, `change_password.html`, `pos/screen.html`, `pos/history.html`, `pos/receipt.html`, `inventory/overview.html`, `inventory/log.html`, `reports/overview.html` |
| **Chart.js** | `4.4.1` (`cdnjs.cloudflare.com`) | `admin_dashboard.html` (`admin_dashboard.js`), `cashier_dashboard.html` (`cashier_dashboard.js`), `reports/overview.html` (`reports.js`) |
| **Google Fonts** | `Playfair Display` & `DM Sans` (`fonts.googleapis.com`) | `dashboard.css`, `list.css`, `orders/*.html` |

### Missing / Unintegrated External Services

- **Payment Gateways:** None (no Stripe, PayPal, Flutterwave, Selcom, M-Pesa API, or AzamPay integration). Online orders do not collect payment; POS records payment method (`cash`, `mobile_money`, `card`) manually.
- **Email Service:** `accounts/views.py` calls `django.core.mail.send_mail`, but `settings.py` defines no `EMAIL_BACKEND`, `EMAIL_HOST`, or `DEFAULT_FROM_EMAIL`.
- **Cloud Storage:** Local filesystem only (`MEDIA_ROOT = os.path.join(BASE_DIR, 'media')`); no `django-storages`, S3, or Supabase Storage client.
- **Background Workers / Task Queues:** None (no Celery, Django-Q, or Huey).
- **Environment Variable Loader:** `os.environ.get(...)` is used in `settings.py`, but `python-dotenv` is not installed/used.

---

## 1.4 System Components & Functionality Matrix

| Component | Purpose | Main Functionality | App | Models | Views | URLs / Endpoints | Templates / Frontend | DB Tables | Relationships | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Authentication & Authorization** | Role-based login, registration, logout, password reset | Smart single-form login detecting email (Admin), digits (Cashier), or username (Customer); customer registration; logout; broken password reset | `accounts` | `User` | `login_view`, `register`, `logout_view`, `forgot_password`, `reset_password` | `/`, `/register/`, `/logout/`, `/forgot-password/`, `/reset-password/<uidb64>/<token>/` | `login.html`, `register.html`, `forgot_password.html` (`reset_password.html` missing) | `accounts_user`, `django_session` | Used by all protected views & `CashierOrAdminMixin` / `cashier_or_admin_required` | **Partially Implemented** (reset flow broken; dashboards/inventory/reports/products lack role checks) |
| **User / Cashier Management** | Admin management of cashier staff accounts | List cashiers, add cashier with `staff_number`, edit cashier, toggle `is_active`, reset cashier password | `accounts` | `User` | `cashier_list`, `cashier_add`, `cashier_edit`, `cashier_toggle`, `cashier_reset_password` | `/cashiers/`, `/cashiers/add/`, `/cashiers/<pk>/edit/`, `/cashiers/<pk>/toggle/`, `/cashiers/<pk>/reset-password/` | `cashier_list.html`, `cashier_form.html`, `cashier_reset_password.html` | `accounts_user` | Cashiers create `POS.Sale` records | **Implemented** (requires `role == 'admin'`) |
| **Customer Management** | Admin oversight of registered customers | Search & paginate customers, view customer profile & order history, activate/deactivate customer | `accounts` | `User`, `Order` | `customer_list`, `customer_detail`, `customer_toggle` | `/customers/`, `/customers/<pk>/detail/`, `/customers/<pk>/toggle/` | `customer_list.html`, `customer_detail.html` | `accounts_user`, `orders_order`, `orders_orderitem` | Customers place `orders.Order` | **Partially Implemented** (`total_spent` omits `quantity` multiplication) |
| **Product Management** | Catalog browsing & product CRUD | Active product catalog with JS search; admin product list, create, update, safe delete (falls back to `is_active=False` on `ProtectedError`) | `products` | `Product`, `Category` | `product_list`, `manage_products`, `add_product`, `update_product`, `delete_product` | `/products/`, `/manage/`, `/add/`, `/update/<pk>/`, `/delete/<pk>/` | `product_list.html`, `manage_products.html`, `product_form.html`, `script.js` | `products_product`, `products_category` | Referenced by `CartItem`, `OrderItem`, `SaleItem`, `StockMovement` | **Partially Implemented** (CRUD views lack auth/admin guard; `unit` & `allow_decimal` omitted from `ProductForm`; `delete_product` accepts GET) |
| **Category Management** | Product categorization | Auto-creation via `Category.objects.get_or_create` in `ProductForm.clean_category`; Django Admin registration | `products` | `Category` | Handled via `ProductForm` & Django Admin | `/admin/products/category/` | Text input in `product_form.html` | `products_category` | One-to-many to `Product` (`SET_NULL`) | **Partially Implemented** (no dedicated category CRUD UI; case-sensitive `get_or_create`) |
| **Shopping Cart** | Temporary basket for online customers | Session-backed add, update quantity, remove, clear, total items context processor | `cart` | `Cart`, `CartItem` (unused in views) | `cart_detail`, `cart_add`, `cart_remove`, `cart_update` | `/cart/`, `/cart/add/<id>/`, `/cart/remove/<id>/`, `/cart/update/<id>/` | `cart_detail.html`, `cart.js` | `django_session` (`cart_cart`, `cart_cartitem` unused) | Consumed by `orders.views.place_order` | **Partially Implemented** (DB cart models & login sync inactive; no stock validation; GET crash on `cart_update`) |
| **Order Management** | Online customer order lifecycle | Order review & placement from cart, customer order list, confirmation view, pending cancellation, staff order list with status filter & status update | `orders` | `Order`, `OrderItem` | `place_order`, `customer_order_list`, `order_confirmation`, `order_summary`, `cancel_order`, `OrderListView`, `OrderDetailView` | `/orders/place/`, `/orders/my-orders/`, `/orders/confirmation/<pk>/`, `/orders/orders`, `/orders/order-summary/<pk>/`, `/orders/all/`, `/orders/all/<pk>/` | `order_summary.html`, `order_confirmation.html`, `customer_order_list.html`, `order_list.html`, `order_detail.html` | `orders_order`, `orders_orderitem` | Triggers `inventory.signals.handle_order_stock` on `confirmed`/`cancelled` | **Partially Implemented** (no stock check on placement; no UI button wired to `cancel_order`; cancel-from-pending stock bug) |
| **Payment Management** | Payment recording & tracking | POS captures `payment_method` (`cash`/`mobile_money`/`card`), `amount_paid`, `change_due` on `Sale`; no online order payment | `POS` | `Sale` | `process_sale`, `receipt` | `/POS/process/`, `/POS/receipt/<sale_id>/` | `pos/screen.html`, `pos/receipt.html` | `POS_sale` | Stored directly on `POS_sale` | **Partially Implemented** (POS payment tracking only; no payment validation `amount_paid >= total`; no online checkout payment) |
| **Point of Sale (POS)** | In-store cashier checkout terminal | Product grid & AJAX search, interactive JS cart, quick cash amounts, atomic sale creation, printable receipt, daily sale history, sale refund | `POS` | `Sale`, `SaleItem` | `pos_screen`, `process_sale`, `receipt`, `sale_history`, `refund_sale`, `product_search`, `product_detail` | `/POS/screen/`, `/POS/process/`, `/POS/receipt/<id>/`, `/POS/history/`, `/POS/refund/<id>/`, `/POS/api/search/`, `/POS/api/product/<pk>/` | `screen.html`, `history.html`, `receipt.html`, `pos.js` | `POS_sale`, `POS_saleitem`, `products_product`, `inventory_stockmovement` | Protected by `@cashier_or_admin_required`; deducts stock & logs `StockMovement` | **Implemented** (lacks `select_for_update()`, decimal POS qty support, and unauthenticated login redirect fix) |
| **Inventory & Stock Management** | Real-time stock monitoring & audit trail | Stock overview with `out`/`low`/`ok` status badges, search/filter, manual restocking, movement audit log, automatic signal logging | `inventory` | `StockMovement` | `stock_overview`, `stock_log`, `restock_product` | `/inventory/`, `/inventory/log/`, `/inventory/restock/<pk>/` | `inventory/overview.html`, `inventory/log.html`, `overview.js`, `log.js` | `inventory_stockmovement`, `products_product` | Linked to `Product`, `User`, `Sale` (by `reference`), `Order` (by `reference`) | **Partially Implemented** (missing role guard; `StockMovement` fields are `IntegerField` vs `DecimalField` on `Product`; cancel-order bug) |
| **Sales Management** | Combined sales tracking | Tracked via `POS.Sale` (in-store) and `orders.Order` (online) | `POS`, `orders` | `Sale`, `SaleItem`, `Order`, `OrderItem` | `sale_history`, `OrderListView` | `/POS/history/`, `/orders/all/` | `pos/history.html`, `orders/order_list.html` | `POS_sale`, `orders_order` | Summarized in `admin_dashboard` & `reports` | **Implemented** |
| **Reports & Analytics** | Business performance & CSV export | Period/custom-date filtering, POS + order revenue KPIs, payment/category/order charts, top products, stock report, CSV download | `reports` | None (queries `Sale`, `SaleItem`, `Order`, `Product`) | `report_overview`, `export_csv` | `/reports/`, `/reports/export/` | `reports/overview.html`, `reports.js`, `reports.css` | Reads `POS_sale`, `POS_saleitem`, `orders_order`, `orders_orderitem`, `products_product`, `products_category` | Cross-app read-only aggregation | **Partially Implemented** (missing admin role check; revenue/stock value formulas & `reports.js` order chart index bugs) |
| **Dashboard** | Role-specific landing hubs | Admin dashboard (KPIs, 5 Chart.js charts, tables), Cashier dashboard (personal KPIs, 2 charts, recent sales), Customer dashboard (placeholder links) | `accounts` | Queries `Sale`, `SaleItem`, `Order`, `Product` | `admin_dashboard`, `cashier_dashboard`, `customer_dashboard` | `/dashboard/admin/`, `/dashboard/cashier/`, `/dashboard/customer/` | `dashboard_base.html`, `admin_dashboard.html`, `cashier_dashboard.html`, `customer_dashboard.html` | Reads `POS_*`, `orders_*`, `products_*`, `accounts_shopsettings` | Entry point after login | **Partially Implemented** (no role checks on dashboards; `customer_dashboard` is a minimal stub with `<p>essau</p>`) |
| **Settings** | Shop branding & threshold config | Singleton `ShopSettings` editing (name, address, phone, currency, receipt footer, low stock threshold, items/page, logo upload/delete), admin password change | `accounts` | `ShopSettings` | `shop_settings_view`, `change_password` | `/settings/`, `/settings/password/` | `settings.html`, `change_password.html` | `accounts_shopsettings`, `accounts_user` | Injected globally via `accounts.context_processors.shop_settings` | **Implemented** (`low_stock_alert` & `items_per_page` mostly ignored by views; `currency` hardcoded as `TZS` in most templates) |
| **Supplier Management** | Vendor records | — | — | — | — | — | — | — | — | **Missing** (no model, view, or template exists) |
| **Purchase Management** | Purchase orders / stock procurement | — | — | — | — | — | — | — | — | **Missing** (only simple manual restock in `inventory`) |
| **Expense Management** | Operating costs & profit calculation | — | — | — | — | — | — | — | — | **Missing** (no expense model or cost price on `Product`) |
| **Notifications** | Email/in-app/SMS alerts | Only synchronous `send_mail` in `forgot_password` + Django `messages` flash alerts | `accounts`, `POS`, `inventory` | — | `forgot_password`, `cashier_*`, `refund_sale`, `restock_product` | — | Alert banners in templates | — | — | **Missing / Minimal** (no persistent notifications model or configured SMTP) |

---

## 1.5 Backend Architecture

### Configuration (`ecomm/settings.py`)
- **Custom User Model:** `AUTH_USER_MODEL = 'accounts.User'`.
- **Database:** SQLite (`BASE_DIR / "db.sqlite3"`).
- **Authentication Backends (`AUTHENTICATION_BACKENDS`):**
  1. `accounts.backends.EmailBackend` — matches `User.objects.get(email=identifier, role='admin')`
  2. `accounts.backends.StaffNumberBackend` — matches `User.objects.get(staff_number=identifier, role='cashier')`
  3. `accounts.backends.UsernameBackend` — matches `User.objects.get(username=identifier, role='customer')`
- **Middleware:** `SecurityMiddleware` -> `WhiteNoiseMiddleware` -> `SessionMiddleware` -> `CommonMiddleware` -> `CsrfViewMiddleware` -> `AuthenticationMiddleware` -> `MessageMiddleware` -> `XFrameOptionsMiddleware` -> `BrokenLinkEmailsMiddleware`.
- **Template Context Processors:** Standard `request`, `auth`, `messages`, `debug`, plus custom `cart.context_processors.cart_total` and `accounts.context_processors.shop_settings`.
- **Static & Media:** `STATIC_URL = '/static/'`, `STATIC_ROOT = BASE_DIR / 'staticfiles'`, `STATICFILES_DIRS = [BASE_DIR / 'static']` (missing dir), `STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'`, `MEDIA_URL = '/media/'`, `MEDIA_ROOT = BASE_DIR / 'media'`.

### URL Routing Architecture (`ecomm/urls.py`)

| Prefix | Included App | Configured Namespace | App `app_name` | Notes & Discrepancies |
| :--- | :--- | :--- | :--- | :--- |
| `/admin/` | `django.contrib.admin` | `admin` | — | Built-in Django Admin |
| `/` | `accounts.urls` | None | None | **Bug:** `POS/decorators.py` redirects to `'accounts:login'` (`NoReverseMatch`) |
| `/` | `products.urls` | None | None | **Bug:** `cart/views.py` fallback redirects to `'products:product_list'` (`NoReverseMatch`) |
| `/cart/` | `cart.urls` | `cart` | `'cart'` | Consistent |
| `/orders/` | `orders.urls` | `orders` | `'order'` | Namespace overridden to `'orders'` in `ecomm/urls.py` |
| `/POS/` | `POS.urls` | `POS` | `'pos'` | Templates reverse `'pos:...'` via `app_name='pos'`; `ecomm/urls.py` passes `namespace='POS'` |
| `/inventory/` | `inventory.urls` | `inventory` | `'inventory'` | Consistent |
| `/reports/` | `reports.urls` | `reports` | `'reports'` | Consistent |
| `/media/...` | `django.conf.urls.static` | — | — | Only serves media when `DEBUG=True` |

### Request Lifecycle Flow

```text
Browser HTTP Request
  └─> Gunicorn / WSGI (ecomm.wsgi.application)
        └─> SecurityMiddleware & WhiteNoiseMiddleware (serves /static/* directly)
              └─> SessionMiddleware & AuthenticationMiddleware (resolves accounts.User from session)
                    └─> CsrfViewMiddleware (enforces CSRF token on POST/JSON)
                          └─> ecomm.urls -> App urls.py -> View (FBV or CBV)
                                ├─> Auth / Role Check (@login_required / @cashier_or_admin_required / CashierOrAdminMixin)
                                ├─> Business Logic & ORM Queries (atomic transactions in POS.views.process_sale & refund_sale)
                                ├─> Post-save Signals (inventory.signals on Order/Sale; products.signals on Product image)
                                └─> Template Render (injects cart_total & shop_settings) or JsonResponse / CSV HttpResponse
```

### Signal Handlers Audit

1. **`accounts/signals.py` (`save_session_cart_to_db`):** Intended to copy `request.session['cart']` into `cart.models.Cart` / `CartItem` on `user_logged_in`. **Currently inactive** because `accounts/apps.py` defines `def ready(self):` at module level (outside `class AccountsConfig`).
2. **`products/signals.py` (`delete_image_on_product_delete`, `delete_old_image_on_product_update`):** Registered properly in `ProductsConfig.ready()`. Calls `os.path.isfile(instance.image.path)` and `os.remove(...)` — **incompatible with remote object storage (e.g. Supabase Storage)** because remote storage backends do not implement `.path`.
3. **`inventory/signals.py` (`handle_sale_stock`, `handle_order_stock`):** Registered in `InventoryConfig.ready()`.
   - `handle_sale_stock` skips sale deduction (handled in `POS/views.py`) and acts as a fallback to restore stock on `Sale.STATUS_REFUNDED`.
   - `handle_order_stock` reduces stock when `Order.status == 'confirmed'` (clamping `max(0, product.quantity)` without checking pre-existing stock) and restores stock whenever `Order.status == 'cancelled'` (even if the order transitioned directly from `'pending'` and never deducted stock).

---

## 1.6 Frontend Architecture

### Design System & Styling
- **Visual Theme:** Custom "Dark Luxury" UI built with pure CSS (no Bootstrap or Tailwind). Uses dark obsidian backgrounds (`#080808`, `#0f0f0f`, `#111`, `#1a1a1a`), muted borders (`#222`, `#2a2a2a`), metallic gold accents (`#c4a45d`, `#d4a94a`), and `Playfair Display` + `DM Sans` / `DM Mono` typography.
- **Layout Pattern:**
  - `accounts/templates/accounts/dashboard_base.html` provides the shared sidebar + sticky topbar + mobile drawer layout for `admin_dashboard.html`, `cashier_dashboard.html`, and `customer_dashboard.html`.
  - All other templates (`products/*`, `cart/*`, `orders/*`, `POS/*`, `inventory/*`, `reports/*`, `accounts/cashier_*`, `accounts/customer_*`, `accounts/settings.html`) are standalone HTML documents importing per-app CSS or embedding `<style>` blocks directly in the HTML.

### Page-to-Backend Mapping

| Template | URL Route | View | Backend Operations | Frontend JS |
| :--- | :--- | :--- | :--- | :--- |
| `accounts/login.html` | `/` | `login_view` | Authenticates via `EmailBackend` / `StaffNumberBackend` / `UsernameBackend` | Inline JS (`detectRole` — broken because `#detected-role` is commented out) |
| `accounts/register.html` | `/register/` | `register` | Validates `CustomerRegisterForm`, sets `role='customer'`, saves `User` | None |
| `accounts/forgot_password.html` | `/forgot-password/` | `forgot_password` | Sends reset link via `send_mail` (**template mismatch:** contains `password1`/`password2` inputs instead of `identifier`) | Inline `checkStrength`, `togglePwd` |
| *(Missing)* `accounts/reset_password.html` | `/reset-password/<uidb64>/<token>/` | `reset_password` | Validates token, updates password (**raises `TemplateDoesNotExist`**) | — |
| `accounts/admin_dashboard.html` | `/dashboard/admin/` | `admin_dashboard` | Aggregates POS/Order revenue, low stock, top products, 7-day & pie chart data | `Chart.js 4.4.1`, `admin_dashboard.js` |
| `accounts/cashier_dashboard.html` | `/dashboard/cashier/` | `cashier_dashboard` | Aggregates cashier's today/week sales & payment breakdown | `Chart.js 4.4.1`, `cashier_dashboard.js` |
| `accounts/customer_dashboard.html` | `/dashboard/customer/` | `customer_dashboard` | Renders static placeholder (`<p>essau</p>`) and nav links | `dashboard.js` |
| `accounts/cashier_list.html` | `/cashiers/` | `cashier_list` | Lists `User(role='cashier')` | Inline `confirm()` |
| `accounts/cashier_form.html` | `/cashiers/add/`, `/cashiers/<pk>/edit/` | `cashier_add`, `cashier_edit` | Creates/updates cashier `User` | Inline `togglePwd()` |
| `accounts/cashier_reset_password.html` | `/cashiers/<pk>/reset-password/` | `cashier_reset_password` | Updates cashier password | Inline `togglePwd()` |
| `accounts/customer_list.html` | `/customers/` | `customer_list` | Searches (`q`) and paginates `User(role='customer')` (20/page) | Inline `confirm()` |
| `accounts/customer_detail.html` | `/customers/<pk>/detail/` | `customer_detail` | Fetches customer orders & `total_spent` | None |
| `accounts/settings.html` | `/settings/` | `shop_settings_view` | Reads/saves `ShopSettings` singleton (`pk=1`) & logo | Inline `previewLogo()`, `handleRemove()` |
| `accounts/change_password.html` | `/settings/password/` | `change_password` | Verifies & updates admin password, refreshes session hash | Inline `togglePwd()` |
| `products/product_list.html` | `/products/` | `product_list` | Lists `Product.objects.filter(is_active=True)` | `products/js/script.js` (DOM search filter) |
| `products/manage_products.html` | `/manage/` | `manage_products` | Lists all `Product` records (active & inactive) | None |
| `products/product_form.html` | `/add/`, `/update/<pk>/` | `add_product`, `update_product` | `ProductForm` create/update | None |
| `cart/cart_detail.html` | `/cart/` | `cart_detail` | Renders session `Cart` items and totals; posts to `orders:place_order` | `cart/js/cart.js` |
| `orders/order_summary.html` | `/orders/place/` (GET) / `/orders/order-summary/<pk>/` | `place_order`, `order_summary` | Reviews cart before confirmation | None |
| `orders/order_confirmation.html` | `/orders/confirmation/<pk>/` | `order_confirmation` | Displays placed `Order` & `OrderItem`s | None |
| `orders/customer_order_list.html` | `/orders/my-orders/` | `customer_order_list` | Lists logged-in customer's orders | None |
| `orders/order_list.html` | `/orders/all/` | `OrderListView` | Lists all orders with status counts & filter tabs | None |
| `orders/order_detail.html` | `/orders/all/<pk>/` | `OrderDetailView` | Displays order details; POST updates `Order.status` | None |
| `POS/screen.html` | `/POS/screen/` | `pos_screen` | Loads active in-stock products; JS posts JSON to `/POS/process/` & queries `/POS/api/search/` | `pos/js/pos.js` |
| `POS/history.html` | `/POS/history/` | `sale_history` | Lists `Sale` records by date; POST refunds via `/POS/refund/<id>/` | Inline `confirm()` |
| `POS/receipt.html` | `/POS/receipt/<sale_id>/` | `receipt` | Printable 80mm-style receipt using `shop_settings` | `window.print()` |
| `inventory/overview.html` | `/inventory/` | `stock_overview` | Classifies active products (`out`/`low`/`ok`); POST restocks to `/inventory/restock/<pk>/` | `inventory/js/overview.js` |
| `inventory/log.html` | `/inventory/log/` | `stock_log` | Filters last 200 `StockMovement` rows by product & movement type | `inventory/js/log.js` |
| `reports/overview.html` | `/reports/` | `report_overview` | Aggregates revenue, payment, category, top product, order status, stock metrics; links to `/reports/export/` | `Chart.js 4.4.1`, `reports/js/reports.js` |

### Notable Frontend Defects Discovered
1. `POS/static/pos/js/pos.js` uses `innerHTML` with unescaped `${item.name}` and `${p.name}` (DOM XSS risk if product names contain HTML).
2. `reports/static/reports/js/reports.js` line 28 sets `ORDER_STATUS_DATA = [ORD_PENDING, 0, 0, ORD_COMPLETED, ORD_CANCELLED, ORD_CONFIRMED, ORD_PROCESSING]`, causing Confirmed and Processing counts to always render as `0` in the doughnut chart.
3. `accounts/templates/accounts/login.html` comments out `#detected-role` and `#detected-text` in HTML while JS attaches an `input` listener referencing them, throwing a JS `TypeError` on every keystroke.
4. `products/img/default.jpg` is placed outside `products/static/`, causing broken image links (`{% static 'products/img/default.jpg' %}`) across 6 templates.

---

## 1.7 Database Architecture & Entity Relationship Diagram (ERD)

### Current Database Configuration & Live Table Inventory (`db.sqlite3`)

`ecomm/settings.py` configures `django.db.backends.sqlite3` at `BASE_DIR / "db.sqlite3"`. Inspection of `db.sqlite3` shows **20 tables** (excluding `sqlite_sequence`):

| Table Name | App / Source | Row Count | Purpose |
| :--- | :--- | :--- | :--- |
| `accounts_user` | `accounts.User` | 7 | Custom user table (admin, cashier, customer) |
| `accounts_shopsettings` | `accounts.ShopSettings` | 1 | Singleton shop configuration (`pk=1`) |
| `accounts_user_groups` | `accounts.User.groups` | 0 | M2M link to `auth_group` |
| `accounts_user_user_permissions` | `accounts.User.user_permissions` | 0 | M2M link to `auth_permission` |
| `products_category` | `products.Category` | 3 | Product categories |
| `products_product` | `products.Product` | 5 | Product catalog & live stock quantity |
| `cart_cart` | `cart.Cart` | 0 | Unused persistent cart header |
| `cart_cartitem` | `cart.CartItem` | 0 | Unused persistent cart lines |
| `orders_order` | `orders.Order` | 2 | Online customer orders |
| `orders_orderitem` | `orders.OrderItem` | 3 | Line items for online orders |
| `POS_sale` | `POS.Sale` | 7 | In-store POS sales |
| `POS_saleitem` | `POS.SaleItem` | 7 | Line items for POS sales |
| `inventory_stockmovement` | `inventory.StockMovement` | 10 | Audit trail of stock changes |
| `django_session` | `django.contrib.sessions` | 22 | Session state & session shopping cart JSON |
| `django_migrations` | Django core | 30 | Applied migration history |
| `django_content_type` | `django.contrib.contenttypes` | 16 | Model content types |
| `auth_permission` | `django.contrib.auth` | 64 | Permissions |
| `auth_group` | `django.contrib.auth` | 0 | Permission groups |
| `auth_group_permissions` | `django.contrib.auth` | 0 | Group permissions |
| `django_admin_log` | `django.contrib.admin` | 0 | Django Admin audit log |

### Complete Custom Model & Schema Reference

#### 1. `accounts.User` (`accounts_user`) — inherits `AbstractUser`
| Field | Django Type | SQLite Type | Constraints / Key | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `BigAutoField` | `INTEGER` | PK | Inherited auto primary key |
| `username` | `CharField(150)` | `varchar(150)` | `UNIQUE`, `NOT NULL` | Used by Customer login |
| `password` | `CharField(128)` | `varchar(128)` | `NOT NULL` | PBKDF2-SHA256 hash |
| `first_name` / `last_name` | `CharField(150)` | `varchar(150)` | `NOT NULL` | Blank allowed |
| `email` | `EmailField(254)` | `varchar(254)` | `UNIQUE`, `NULL`, `blank=True` | Used by Admin login (`EmailBackend`) |
| `staff_number` | `CharField(20)` | `varchar(20)` | `UNIQUE`, `NULL`, `blank=True` | Used by Cashier login (`StaffNumberBackend`) |
| `role` | `CharField(20)` | `varchar(20)` | Choices: `admin`, `cashier`, `customer`; default `'customer'` | Primary RBAC discriminator |
| `is_staff`, `is_active`, `is_superuser` | `BooleanField` | `bool` | `NOT NULL` | Standard Django flags |
| `last_login`, `date_joined` | `DateTimeField` | `datetime` | `last_login` nullable | Standard timestamps |

#### 2. `accounts.ShopSettings` (`accounts_shopsettings`)
| Field | Django Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `BigAutoField` | PK (`get()` uses `pk=1`) | Singleton row identifier |
| `shop_name` | `CharField(100)` | default `'ShopOS'` | Storefront & receipt header |
| `shop_address` | `TextField` | default `''` | Store address |
| `shop_phone` | `CharField(20)` | default `''` | Contact phone |
| `currency` | `CharField(10)` | default `'TZS'` | Configured currency code |
| `receipt_footer` | `TextField` | default `'Thank you for your purchase!'` | Printed on POS receipts |
| `logo` | `ImageField(upload_to='settings/')` | `NULL`, `blank=True` | Uploaded shop logo |
| `low_stock_alert` | `PositiveIntegerField` | default `5` | Configurable low-stock threshold |
| `items_per_page` | `PositiveIntegerField` | default `20` | Pagination page size |
| `updated_at` | `DateTimeField` | `auto_now=True` | Last updated timestamp |

#### 3. `products.Category` (`products_category`)
| Field | Django Type | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `AutoField` (migration 0003) / `BigAutoField` (model drift) | PK | Category identifier |
| `name` | `CharField(100)` | `UNIQUE`, `NOT NULL` | Category display name |

#### 4. `products.Product` (`products_product`)
| Field | Django Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `AutoField` | PK (explicit `AutoField`) | Product ID |
| `name` | `CharField(200)` | `NOT NULL` | Product name |
| `category` | `ForeignKey(Category)` | `on_delete=SET_NULL`, `null=True` | Optional category link |
| `quantity` | `DecimalField(10, 3)` | default `0` | Current stock quantity (supports decimals) |
| `unit` | `CharField(20)` | Choices: `piece`, `kg`, `g`, `ltr`, `ml`, `pkt`, `box`, `dozen`, `bottle`; default `'piece'` | Unit of measure |
| `allow_decimal` | `BooleanField` | default `False` | Intended fractional sale flag |
| `price` | `DecimalField(10, 2)` | `NOT NULL` | Selling unit price |
| `description` | `TextField` | `NULL`, `blank=True` | Catalog description |
| `image` | `ImageField(upload_to='products/')` | `NULL`, `blank=True` | Product image |
| `created_at` / `updated_at` | `DateTimeField` | `auto_now_add` / `auto_now` | Audit timestamps |
| `is_active` | `BooleanField` | default `True` | Soft-delete / catalog visibility flag |

#### 5. `cart.Cart` (`cart_cart`) & `cart.CartItem` (`cart_cartitem`) — *Currently Unused*
- `Cart`: `id` (PK), `user` (`OneToOneField(User, on_delete=CASCADE, related_name='db_cart')`), `created_at`, `updated_at`.
- `CartItem`: `id` (PK), `cart` (`FK(Cart, CASCADE, related_name='items')`), `product` (`FK(Product, CASCADE)`), `quantity` (`PositiveIntegerField(default=1)`).

#### 6. `orders.Order` (`orders_order`) & `orders.OrderItem` (`orders_orderitem`)
- `Order`: `id` (PK), `customer` (`FK(User, CASCADE, related_name='orders')`), `created_by` (`FK(User, SET_NULL, null=True, related_name='orders_created')`), `status` (`CharField(20)`, choices: `pending`, `confirmed`, `completed`, `cancelled`, `processing`; default `'pending'`), `created_at` (`auto_now_add=True`), `note` (`TextField(blank=True)`).
- `OrderItem`: `id` (PK), `order` (`FK(Order, CASCADE, related_name='order_items')`), `product` (`FK(Product, CASCADE)`), `quantity` (`PositiveIntegerField`), `price` (`DecimalField(10, 2)` — unit price snapshot).

#### 7. `POS.Sale` (`POS_sale`) & `POS.SaleItem` (`POS_saleitem`)
- `Sale`: `id` (PK), `cashier` (`FK(User, PROTECT, related_name='sales')`), `sale_number` (`CharField(20)`, `UNIQUE`, `editable=False`, format `POS-YYYYMMDD-NNNN`), `payment_method` (`CharField(20)`, choices: `cash`, `mobile_money`, `card`; default `'cash'`), `status` (`CharField(20)`, choices: `completed`, `refunded`; default `'completed'`), `total_amount`, `amount_paid`, `change_due` (`DecimalField(12, 2)`, default `0`), `notes` (`TextField(blank=True)`), `created_at` (`auto_now_add=True`).
- `SaleItem`: `id` (PK), `sale` (`FK(Sale, CASCADE, related_name='items')`), `product` (`FK(Product, PROTECT)`), `quantity` (`PositiveIntegerField`), `unit_price` (`DecimalField(10, 2)`).

#### 8. `inventory.StockMovement` (`inventory_stockmovement`)
- `id` (PK), `product` (`FK(Product, CASCADE, related_name='movements')`), `movement_type` (`CharField(20)`, choices: `sale`, `order`, `refund`, `restock`, `adjustment`), `quantity` (`IntegerField` — negative out, positive in), `quantity_before` (`IntegerField`), `quantity_after` (`IntegerField`), `reference` (`CharField(50, blank=True)` — `sale_number` or `ORD-<id>`), `note` (`TextField(blank=True)`), `created_by` (`FK(User, SET_NULL, null=True, blank=True)`), `created_at` (`auto_now_add=True`).

### Database Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    accounts_user ||--o| cart_cart : "has db_cart (unused)"
    accounts_user ||--o{ orders_order : "places as customer"
    accounts_user ||--o{ orders_order : "creates as created_by"
    accounts_user ||--o{ POS_sale : "processes as cashier"
    accounts_user ||--o{ inventory_stockmovement : "logs as created_by"

    products_category ||--o{ products_product : "categorizes"

    cart_cart ||--|{ cart_cartitem : "contains"
    products_product ||--o{ cart_cartitem : "referenced in"

    orders_order ||--|{ orders_orderitem : "contains"
    products_product ||--o{ orders_orderitem : "ordered in"

    POS_sale ||--|{ POS_saleitem : "contains"
    products_product ||--o{ POS_saleitem : "sold in"

    products_product ||--o{ inventory_stockmovement : "tracks stock for"

    accounts_user {
        bigint id PK
        varchar username UK
        varchar email UK
        varchar staff_number UK
        varchar role
        bool is_active
        bool is_staff
        bool is_superuser
    }

    accounts_shopsettings {
        bigint id PK
        varchar shop_name
        varchar currency
        int low_stock_alert
        int items_per_page
        varchar logo
    }

    products_category {
        int id PK
        varchar name UK
    }

    products_product {
        int id PK
        int category_id FK
        varchar name
        decimal quantity
        varchar unit
        bool allow_decimal
        decimal price
        bool is_active
    }

    cart_cart {
        bigint id PK
        bigint user_id UK,FK
        datetime created_at
    }

    cart_cartitem {
        bigint id PK
        bigint cart_id FK
        int product_id FK
        int quantity
    }

    orders_order {
        bigint id PK
        bigint customer_id FK
        bigint created_by_id FK
        varchar status
        datetime created_at
    }

    orders_orderitem {
        bigint id PK
        bigint order_id FK
        int product_id FK
        int quantity
        decimal price
    }

    POS_sale {
        bigint id PK
        bigint cashier_id FK
        varchar sale_number UK
        varchar payment_method
        varchar status
        decimal total_amount
        decimal amount_paid
        decimal change_due
        datetime created_at
    }

    POS_saleitem {
        bigint id PK
        bigint sale_id FK
        int product_id FK
        int quantity
        decimal unit_price
    }

    inventory_stockmovement {
        bigint id PK
        int product_id FK
        bigint created_by_id FK
        varchar movement_type
        int quantity
        int quantity_before
        int quantity_after
        varchar reference
        datetime created_at
    }
```

### Database Integrity & Design Assessment
1. **Data Type Mismatch (`Decimal` vs `Integer`):** `Product.quantity` was upgraded to `DecimalField(max_digits=10, decimal_places=3)` in `products/migrations/0003_*`, while `StockMovement.quantity`, `quantity_before`, `quantity_after` remain `IntegerField` and `SaleItem.quantity` / `OrderItem.quantity` / `CartItem.quantity` remain `PositiveIntegerField`. Fractional sales (`allow_decimal=True`) cannot be accurately stored in `SaleItem`, `OrderItem`, or `StockMovement`.
2. **Duplicate / Unused Cart Persistence:** `cart_cart` and `cart_cartitem` exist in the database but contain `0` rows because `cart/views.py` operates solely on `request.session['cart']` and `accounts/apps.py` fails to register `accounts/signals.py`.
3. **Referential Integrity Risks:**
   - `OrderItem.product` uses `on_delete=models.CASCADE` (unlike `SaleItem.product` which uses `PROTECT`), meaning deleting a product not yet in `SaleItem` would silently erase historical `OrderItem` rows.
   - `StockMovement` links to `Sale` and `Order` only via a loose string `reference` (`POS-YYYYMMDD-NNNN` or `ORD-<id>`), without foreign keys or a database `UNIQUE` constraint on `(reference, movement_type, product)`.
4. **Concurrency & Sequence Collisions:** `Sale._generate_sale_number()` uses `Sale.objects.filter(created_at__date=...).count() + 1`, which is vulnerable to `IntegrityError` (`UNIQUE` violation on `sale_number`) under concurrent POS checkouts or after row deletion.
5. **Migration Drift:** `products/migrations/0003_*` left `Category.id` as `AutoField`, while Django 6.1.4 expects `BigAutoField` (`ProductsConfig` lacks `default_auto_field`).

---

## 1.8 System Architecture & Workflow Diagrams

### Diagram 1: Overall System Architecture

```mermaid
flowchart TB
    subgraph Users["System Users"]
        Admin["Admin User"]
        Cashier["Cashier User"]
        Customer["Customer User"]
    end

    subgraph Frontend["Browser / Frontend Layer"]
        Templates["Django Templates (Dark Luxury UI)"]
        StaticJS["Vanilla JS + Chart.js 4.4.1 + Font Awesome 6.5.0"]
    end

    subgraph Backend["Django Backend (ecomm + 7 Apps)"]
        Router["URL Router (ecomm/urls.py)"]
        Auth["Auth & RBAC (accounts)"]
        Catalog["Catalog & Cart (products, cart)"]
        OrdersApp["Online Orders (orders)"]
        POSApp["POS & AJAX API (POS)"]
        InvApp["Inventory & Signals (inventory)"]
        RepApp["Reports & CSV Export (reports)"]
    end

    subgraph Storage["Data & File Storage (Current)"]
        SQLite["SQLite Database (db.sqlite3)"]
        MediaFS["Local Media Filesystem (media/)"]
        WhiteNoise["WhiteNoise Static Assets"]
    end

    Admin & Cashier & Customer --> Templates
    Templates --> StaticJS
    Templates -->|HTTP / Form POST| Router
    StaticJS -->|Fetch JSON /POS/api/search & /POS/process| Router

    Router --> Auth & Catalog & OrdersApp & POSApp & InvApp & RepApp
    POSApp -->|Direct Stock Update + StockMovement| InvApp
    OrdersApp -->|post_save Signal| InvApp
    Auth & Catalog & OrdersApp & POSApp & InvApp & RepApp --> SQLite
    Catalog & Auth --> MediaFS
    Templates --> WhiteNoise
```

### Diagram 2: Authentication & Role Routing Architecture

```mermaid
flowchart TD
    Req["POST / (login_view)"] --> CheckInput{"Identifier format"}
    CheckInput -->|"Contains @"| EmailBE["EmailBackend (role=admin)"]
    CheckInput -->|"All digits"| StaffBE["StaffNumberBackend (role=cashier)"]
    CheckInput -->|"Other text"| UserBE["UsernameBackend (role=customer)"]

    EmailBE & StaffBE & UserBE --> Valid{"Valid & is_active?"}
    Valid -->|No| Err["Render login.html with error message"]
    Valid -->|Yes| Session["django.contrib.auth.login() -> django_session"]

    Session --> RoleRoute{"user.role"}
    RoleRoute -->|admin| AdminDash["/dashboard/admin/"]
    RoleRoute -->|cashier| CashierDash["/dashboard/cashier/"]
    RoleRoute -->|customer| CustDash["/dashboard/customer/"]

    subgraph Guards["Actual Endpoint Protection Status"]
        G1["POS/* -> @cashier_or_admin_required (enforced)"]
        G2["orders/all/* -> CashierOrAdminMixin (enforced)"]
        G3["cashiers/*, customers/*, settings/* -> role == admin check (enforced)"]
        G4["dashboards, inventory/*, reports/* -> @login_required ONLY (gap)"]
        G5["products manage/add/update/delete -> NO auth check (gap)"]
    end
```

### Diagram 3: E-Commerce Workflow (Implemented Behavior)

```mermaid
sequenceDiagram
    actor Customer
    participant Browser as Product List / Cart UI
    participant CartApp as cart.views & cart.cart.Cart
    participant OrdersApp as orders.views
    participant DB as SQLite (orders_order / products_product)
    participant Signal as inventory.signals (handle_order_stock)

    Customer->>Browser: Browse /products/ (is_active=True)
    Customer->>CartApp: GET /cart/add/<product_id>/
    CartApp->>DB: Read Product price
    CartApp-->>Browser: Store item in request.session['cart']
    Customer->>CartApp: POST /cart/update/<product_id>/
    CartApp-->>Browser: Update session cart quantity
    Customer->>OrdersApp: POST /orders/place/ (@login_required)
    OrdersApp->>DB: Create Order(status='pending') + OrderItem rows (no stock check)
    OrdersApp-->>Browser: Clear session cart & redirect /orders/confirmation/<pk>/

    Note over OrdersApp,Signal: Later, Admin/Cashier reviews /orders/all/<pk>/
    OrdersApp->>DB: POST status='confirmed' -> Order.save()
    DB->>Signal: post_save(Order, created=False)
    Signal->>DB: Deduct Product.quantity (clamped >= 0) & insert StockMovement(type='order')
```

### Diagram 4: POS & Inventory Workflow (Implemented Behavior)

```mermaid
sequenceDiagram
    actor Staff as Cashier / Admin
    participant POSUI as POS Screen (pos.js)
    participant POSView as POS.views (process_sale / refund_sale)
    participant InvView as inventory.views (restock_product)
    participant DB as SQLite (transaction.atomic)

    Staff->>POSUI: Search or tap product tile (GET /POS/api/search/)
    Staff->>POSUI: Select payment method & amount, click Charge
    POSUI->>POSView: POST /POS/process/ (JSON items, payment_method, amount_paid)
    POSView->>DB: Begin transaction.atomic()
    POSView->>DB: Validate quantity > 0 and product.quantity >= quantity
    POSView->>DB: Create Sale + SaleItem, decrement Product.quantity
    POSView->>DB: Create StockMovement(movement_type='sale', quantity=-qty)
    POSView-->>POSUI: JSON {success, sale_id, sale_number, change}
    POSUI->>POSView: Redirect /POS/receipt/<sale_id>/

    Note over Staff,DB: Refund or Restock Path
    Staff->>POSView: POST /POS/refund/<sale_id>/
    POSView->>DB: Restore Product.quantity, log StockMovement(type='refund'), set Sale.status='refunded'
    Staff->>InvView: POST /inventory/restock/<pk>/
    InvView->>DB: Add quantity to Product.quantity, log StockMovement(type='restock')
```

---

## 1.9 Security Audit

| Severity | Finding | Evidence / File Location | Impact | Recommendation |
| :--- | :--- | :--- | :--- | :--- |
| **Critical** | **Unauthenticated Product CRUD** | `products/views.py` (`manage_products`, `add_product`, `update_product`, `delete_product`) | Any anonymous internet user can view hidden products, add/modify prices/stock, or delete/deactivate products (even via GET link on `/delete/<pk>/`). | Add `@login_required` + admin role check on all four views, and enforce `@require_POST` on `delete_product`. |
| **Critical** | **Missing Role Enforcement on Inventory, Reports, and Dashboards** | `inventory/views.py` (`stock_overview`, `stock_log`, `restock_product`), `reports/views.py` (`report_overview`, `export_csv`), `accounts/views.py` (`admin_dashboard`, `cashier_dashboard`) | Any logged-in `customer` can access business revenue reports, export sales CSVs, view admin analytics, or POST to `/inventory/restock/<pk>/` to alter inventory stock. | Create and apply `@admin_required` / `@cashier_or_admin_required` decorators (matching `POS/decorators.py` after fixing its redirect name). |
| **High** | **Hardcoded Fallback `SECRET_KEY` & `DEBUG='True'` Default** | `ecomm/settings.py` (lines 11–15) | If `SECRET_KEY` or `DEBUG` env vars are omitted in deployment, Django uses an insecure static key tracked in GitHub and exposes debug tracebacks. | Remove insecure fallback in production (`DEBUG = os.environ.get('DEBUG', 'False') == 'True'`), require `SECRET_KEY` env var when `DEBUG=False`, and rotate the key. |
| **High** | **POS Payment & Concurrency Validation Gaps** | `POS/views.py` (`process_sale`, lines 48–124) | 1) Does not verify `amount_paid >= total` for cash sales; 2) Does not validate `payment_method` against `Sale.PAYMENT_CHOICES`; 3) Lacks `select_for_update()` on `Product`, enabling negative stock race conditions on PostgreSQL. | Validate `payment_method`, require `amount_paid >= total`, and lock product rows with `Product.objects.select_for_update()`. |
| **High** | **Stock Inflation Bug on Pending Order Cancellation** | `inventory/signals.py` (`handle_order_stock`, lines 68–89) | Cancelling a `'pending'` order (which never deducted stock) creates a `'refund'` movement and **adds** `item.quantity` to `Product.quantity`. | Only restore stock on cancellation if a corresponding `StockMovement(reference=f'ORD-{instance.id}', movement_type='order')` exists. |
| **Medium** | **DOM XSS via `innerHTML` in POS JS** | `POS/static/pos/js/pos.js` (lines 75–91, 217–225) | `item.name` and `p.name` are interpolated directly into `innerHTML` without HTML escaping. | Use `document.createElement` + `textContent`, or an HTML-escaping helper before inserting strings into `innerHTML`. |
| **Medium** | **GET-triggered State Mutation (`cart_remove`, `delete_product`)** | `cart/views.py` (`cart_remove`), `products/views.py` (`delete_product`), `manage_products.html` | CSRF protection does not apply to GET requests; malicious links/images could trigger product deletion or cart clearing. | Convert `delete_product` and `cart_remove` to POST forms with `{% csrf_token %}` and `@require_POST`. |
| **Medium** | **File Upload Validation & Local Media Exposure** | `accounts/views.py` (`shop_settings_view`), `products/forms.py` (`ProductForm`) | Uploaded images (`logo`, `image`) have no file-size limit or extension/MIME whitelist beyond Pillow parsing, and are stored on ephemeral local disk. | Enforce max upload size and allowed formats (`PNG`/`JPEG`/`WEBP`), and migrate media storage to Supabase Storage. |
| **Medium** | **Missing Production HTTPS/Cookie Hardening** | `ecomm/settings.py` | No `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `CSRF_TRUSTED_ORIGINS`, or `SECURE_PROXY_SSL_HEADER` configured for Render HTTPS proxy. | Conditionally enable HTTPS security headers & `CSRF_TRUSTED_ORIGINS` when `not DEBUG`. |
| **Low** | **Password Policy & Broken Reset Flow** | `accounts/views.py` (`cashier_add`, `cashier_reset_password`, `change_password`, `forgot_password`, `reset_password`) | Manual `len(password) < 6` bypasses Django's `AUTH_PASSWORD_VALIDATORS`; `forgot_password` sends wrong URL `/accounts/reset-password/...` and `reset_password.html` does not exist; `db.sqlite3` & `__pycache__` committed in git. | Use Django `validate_password()`, fix reset URL/templates, and untrack `db.sqlite3` & `__pycache__` from git. |

---

# Document 2: Supabase Integration Technical Guide

## 2.1 Current Database Assessment

1. **Current Engine:** `ecomm/settings.py` (lines 71–76) hardcodes SQLite:
   ```python
   DATABASES = {
       "default": {
           "ENGINE": "django.db.backends.sqlite3",
           "NAME": BASE_DIR / "db.sqlite3",
       }
   }
   ```
2. **Database Dependencies Already Present:** `requirements.txt` already includes `psycopg2-binary` (`2.9.13` in `venv`) and `dj-database-url` (`3.1.2` in `venv`), meaning the environment is already prepared for PostgreSQL connectivity without needing C build tools on Windows or Render.
3. **Migration Compatibility with PostgreSQL:**
   - All **30 applied migrations** across `accounts`, `products`, `cart`, `orders`, `POS`, `inventory`, `admin`, `auth`, `contenttypes`, and `sessions` use standard Django ORM schema operations (`CreateModel`, `AddField`, `AlterField`) with **zero** raw SQLite-only `RunSQL` statements.
   - **Important Drift Found:** Running `manage.py makemigrations --check --dry-run` reports `products/migrations/0004_alter_category_id.py` (`Alter field id on category` from `AutoField` to `BigAutoField`) because `products/apps.py` lacks `default_auto_field = 'django.db.models.BigAutoField'` (while `POS/apps.py`, `inventory/apps.py`, `reports/apps.py` have it or `products/migrations/0003` was generated under Django 5.0.6). This should be resolved cleanly before migrating to PostgreSQL.
4. **SQLite-Specific Behaviors to Watch on PostgreSQL:**
   - **Row-Level Locking:** SQLite silently serializes writes via file locking. On PostgreSQL, concurrent POS sales in `POS/views.py` (`process_sale`) will execute concurrently; `select_for_update()` on `Product` rows inside `transaction.atomic()` becomes essential.
   - **Case Sensitivity (`__icontains` vs exact):** SQLite `LIKE` is case-insensitive for ASCII by default, whereas PostgreSQL `=` and `LIKE` are case-sensitive (`__icontains` maps to `ILIKE`, which works properly, while exact lookups on `email` or `username` in `EmailBackend`/`UsernameBackend` become strictly case-sensitive on PostgreSQL).
   - **Type Strictness:** PostgreSQL rejects passing malformed types (e.g., `Decimal` or string into `IntegerField`) more strictly than SQLite's dynamic typing.
5. **Initialization Requirements:** `accounts.models.ShopSettings.get()` runs `cls.objects.get_or_create(pk=1)` on every page render via `accounts.context_processors.shop_settings` (wrapped in `try/except`). Once migrated, `ShopSettings` row `id=1` should be seeded or auto-created cleanly, and `accounts_shopsettings_id_seq` must be synchronized.

---

## 2.2 Recommended Supabase Architecture

### Diagram 5: Supabase Integration Architecture

```mermaid
flowchart LR
    subgraph Client["Users (Admin / Cashier / Customer)"]
        Browser["Web Browser"]
    end

    subgraph Render["Render.com Web Service"]
        Gunicorn["Gunicorn + Django (ecomm)"]
        WhiteNoise["WhiteNoise (Static CSS/JS)"]
    end

    subgraph Supabase["Supabase Cloud Project"]
        Pooler["Supavisor Pooler (Transaction :6543 / Session :5432)"]
        PG[("Supabase PostgreSQL Database")]
        SupaStorage["Supabase Storage Bucket (media: products/ & settings/)"]
    end

    Browser -->|HTTPS| Gunicorn
    Browser -->|Static Assets| WhiteNoise
    Gunicorn -->|"dj-database-url + psycopg2 (SSL require)"| Pooler
    Pooler --> PG
    Gunicorn -.->|"Optional Phase 3: django-storages S3 API"| SupaStorage
    Browser -.->|"Public Media URLs"| SupaStorage
```

### Architectural Decisions Tailored to This Codebase

1. **Keep Django Authentication (Do NOT Switch to Supabase Auth):**
   - `accounts.User` (`AbstractUser`) stores custom `role` (`admin`/`cashier`/`customer`) and `staff_number`, powered by 3 custom Django auth backends (`EmailBackend`, `StaffNumberBackend`, `UsernameBackend`).
   - All foreign keys (`orders_order.customer_id`, `POS_sale.cashier_id`, `inventory_stockmovement.created_by_id`) and Django session auth (`@login_required`, `request.user`) depend directly on `accounts_user`.
   - Replacing Django Auth with Supabase Auth (JWT) would require rewriting all login/registration/session/RBAC flows with zero business benefit. Keep Django Auth and store `accounts_user` inside Supabase PostgreSQL.
2. **Connection Architecture — Direct vs Session Pooler vs Transaction Pooler:**
   - **Direct Connection (`db.<ref>.supabase.co:5432`):** Uses IPv6 by default on Supabase free/standard tiers unless IPv4 add-on is purchased. Many PaaS hosts (including Render free/starter instances and many Windows ISP networks) lack outbound IPv6!
   - **Supavisor Session Pooler (`aws-0-<region>.pooler.supabase.com:5432`):** IPv4-compatible, supports persistent sessions, `LISTEN`/`NOTIFY`, prepared statements, and Django `migrate` advisory locks. **Best for running `manage.py migrate` and low-concurrency Django web dynos with `CONN_MAX_AGE`.**
   - **Supavisor Transaction Pooler (`aws-0-<region>.pooler.supabase.com:6543`):** IPv4-compatible, multiplexes high connection counts across many workers. Requires `CONN_MAX_AGE = 0` and `DISABLE_SERVER_SIDE_CURSORS = True` in Django `OPTIONS`, and should NOT be used for `migrate` if long-lived locks/session state are needed (use Session Pooler or Direct for `migrate`).
3. **Media Storage Recommendation:**
   - Render's local disk is ephemeral: every deploy/restart deletes `media/products/*` and `media/settings/*`.
   - **Supabase Storage** (via S3-compatible endpoint + `django-storages`/`boto3`) is strongly recommended in Phase 3 for `Product.image` and `ShopSettings.logo`—**after** removing `.path` / `os.remove()` calls in `products/signals.py` and `accounts/views.py` (`shop_settings_view`).

---

## 2.3 Supabase Project Setup Guide

1. **Create Account & Project:** Sign in at Supabase, create a new organization and project (`system-dark-luxury`), choose the nearest region (e.g., `eu-west-1` or `eu-central-1` for East Africa/Tanzania latency), and generate a strong database password (store it in a password manager; avoid unencoded special characters like `@`, `#`, `/` in the password or URL-encode them).
2. **Retrieve PostgreSQL Credentials:**
   - Open **Project Settings -> Database** (or **Connect** button in top bar).
   - Copy the **Session pooler** URI (port `5432`) for migrations & IPv4-compatible persistent connections, and optionally the **Transaction pooler** URI (port `6543`) for pooled web traffic:
     - Session Pooler format: `postgresql://postgres.<project-ref>:<encoded-password>@aws-0-<region>.pooler.supabase.com:5432/postgres`
     - Transaction Pooler format: `postgresql://postgres.<project-ref>:<encoded-password>@aws-0-<region>.pooler.supabase.com:6543/postgres`
3. **Retrieve API URL & Keys (Only Needed When Adding Supabase Storage):**
   - Under **Project Settings -> API**, note `Project URL` (`https://<project-ref>.supabase.co`), `anon` public key, and `service_role` secret key (or **Project Settings -> Storage -> S3 Access Keys** for `django-storages`).
4. **Security & Row Level Security (RLS) Rules:**
   - **Never commit `.env`** (already listed in `.gitignore`) or database passwords to GitHub.
   - **Never expose `service_role` keys** in templates or `POS/static/pos/js/pos.js`.
   - **RLS Reality Check:** Because Django connects to PostgreSQL as the privileged `postgres` user (or pooler role with `BYPASSRLS`), **RLS policies do NOT restrict queries executed by Django views**—authorization must still be enforced in Django views/decorators. Enable RLS on all `public.*` tables in Supabase solely to block unauthorized direct client access via Supabase's PostgREST (`anon`/`authenticated` Data API).

---

## 2.4 Django Configuration Modifications

*(Planned changes — do not apply until approved.)*

### Files to Modify / Add

1. **`requirements.txt`** — Pin or add `python-dotenv` (for local Windows `.env` loading):
   ```text
   django
   gunicorn
   whitenoise
   pillow
   psycopg2-binary
   dj-database-url
   python-dotenv
   ```
2. **`.env` (local only, untracked by `.gitignore`) & `.env.example` (safe template to commit):**
   ```ini
   SECRET_KEY=replace-with-long-random-50-char-secret-key
   DEBUG=True
   ALLOWED_HOSTS=localhost 127.0.0.1 system-dark-luxury.onrender.com
   CSRF_TRUSTED_ORIGINS=https://system-dark-luxury.onrender.com

   # Pooled runtime URL (Session Pooler :5432 or Transaction Pooler :6543)
   DATABASE_URL=postgresql://postgres.<project-ref>:<url-encoded-password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
   # Optional separate direct/session URL for migrations
   DIRECT_DATABASE_URL=postgresql://postgres.<project-ref>:<url-encoded-password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
   ```
3. **`ecomm/settings.py` — Database & Production Hardening:**
   - Load `.env` if present (`from dotenv import load_dotenv; load_dotenv(BASE_DIR / '.env')`).
   - Replace hardcoded `DATABASES` (lines 71–76) with `dj_database_url` supporting automatic fallback to `db.sqlite3` when `DATABASE_URL` is absent (for offline tests/local fallback):
     ```python
     import dj_database_url

     DATABASE_URL = os.environ.get('DATABASE_URL')
     if DATABASE_URL:
         DATABASES = {
             'default': dj_database_url.parse(
                 DATABASE_URL,
                 conn_max_age=int(os.environ.get('DB_CONN_MAX_AGE', '60')),
                 conn_health_checks=True,
                 ssl_require=True,
             )
         }
         # Required if using Supavisor Transaction Pooler (port 6543):
         if os.environ.get('DB_TRANSACTION_POOLER', 'False') == 'True':
             DATABASES['default']['CONN_MAX_AGE'] = 0
             DATABASES['default']['DISABLE_SERVER_SIDE_CURSORS'] = True
     else:
         DATABASES = {
             'default': {
                 'ENGINE': 'django.db.backends.sqlite3',
                 'NAME': BASE_DIR / 'db.sqlite3',
             }
         }
     ```
   - Preserve existing `AUTH_USER_MODEL = 'accounts.User'`, `AUTHENTICATION_BACKENDS`, `TEMPLATES` context processors (`cart_total`, `shop_settings`), `WhiteNoiseMiddleware`, and `MEDIA_*`/`STATIC_*` settings.
   - Fix `STATICFILES_DIRS` warning (`staticfiles.W004`) by only including `BASE_DIR / 'static'` if the directory exists, and add `CSRF_TRUSTED_ORIGINS` from `os.environ.get('CSRF_TRUSTED_ORIGINS', '')`.

### Testing Connectivity (Post-Configuration)
```powershell
.\venv\Scripts\python.exe manage.py check --database default
.\venv\Scripts\python.exe manage.py dbshell -- -c "SELECT version();"
```

---

## 2.5 Database Migration & Existing Data Transfer

> [!IMPORTANT]
> Do **not** delete existing migration files or reset a live database. Preserve all 30 existing migration files and transfer existing `db.sqlite3` records intact.

1. **Back Up Existing SQLite Database:**
   - Copy `db.sqlite3` to a timestamped backup outside the repository (e.g., `db.sqlite3.backup-YYYYMMDD`).
2. **Resolve Model/Migration Drift Before Migrating:**
   - `products/apps.py` should explicitly declare `default_auto_field = 'django.db.models.BigAutoField'` (or `AutoField` matching `0003`)—or generate `products/migrations/0004_alter_category_id.py` cleanly so `makemigrations --check` passes before touching Supabase.
3. **Export Existing Data from SQLite (While Still Pointing at SQLite):**
   ```powershell
   .\venv\Scripts\python.exe manage.py dumpdata --natural-foreign --natural-primary --exclude auth.permission --exclude contenttypes --exclude admin.logentry --exclude sessions.session --indent 2 -o sqlite_data_backup.json
   ```
   *(Verify UTF-8 encoding on Windows PowerShell using `PYTHONUTF8=1` before running `dumpdata` so special characters like `—` or `×` are not corrupted by Windows cp1252.)*
4. **Apply Django Migrations to Supabase PostgreSQL:**
   - Set `DATABASE_URL` to the Supabase **Session Pooler (`:5432`)** or Direct connection.
   - Run `.\venv\Scripts\python.exe manage.py migrate` to create all 20 tables cleanly.
5. **Import Existing Data Preserving Primary & Foreign Keys:**
   ```powershell
   $env:PYTHONUTF8="1"
   .\venv\Scripts\python.exe manage.py loaddata sqlite_data_backup.json
   ```
6. **Reset PostgreSQL Auto-Increment Sequences:**
   - Because `loaddata` inserts explicit primary keys (`id=1..N`), PostgreSQL sequences remain at `1` unless reset. Generate and execute sequence resets for every app:
     ```powershell
     .\venv\Scripts\python.exe manage.py sqlsequencereset accounts products cart orders POS inventory | .\venv\Scripts\python.exe manage.py dbshell
     ```
7. **Validate Imported Records & Integrity:**
   - Compare row counts table-by-table against SQLite (`accounts_user=7`, `accounts_shopsettings=1`, `products_category=3`, `products_product=5`, `orders_order=2`, `orders_orderitem=3`, `POS_sale=7`, `POS_saleitem=7`, `inventory_stockmovement=10`).
   - Verify FK integrity (e.g., `Order.get_total_price()`, `Sale.items.all()`, `Product.category`, `StockMovement.product`).
   - Delete `sqlite_data_backup.json` once validated (never commit it to GitHub as it contains user password hashes).

---

## 2.6 Evaluation of Additional Supabase Services

| Supabase Service | Recommended? | Rationale Specific to System Dark Luxury |
| :--- | :--- | :--- |
| **Supabase PostgreSQL** | **Yes (Required)** | Replaces non-persistent local `db.sqlite3` on Render with durable, concurrent, ACID-compliant PostgreSQL. |
| **Supabase Auth** | **No** | Incompatible with current custom `StaffNumberBackend`, `UsernameBackend`, `EmailBackend`, and `accounts_user` FK architecture without full rewrite. Keep Django Auth. |
| **Supabase Storage** | **Yes (Recommended for Production)** | Render's ephemeral disk wipes `media/products/` and `media/settings/` on every deploy. Using Supabase Storage (S3 protocol) preserves product images and shop logos, provided `.path`/`os.remove` calls in `products/signals.py` and `accounts/views.py` are updated to `field.delete(save=False)`. |
| **Supabase Realtime** | **No** | POS, cart, orders, and dashboards use standard HTTP request/response and short AJAX fetches; no live collaborative WebSocket UI exists. |
| **Supabase Edge Functions** | **No** | All business logic, atomic transactions, and CSV exports are already cleanly handled in Django views. |

---

## 2.7 Testing & Validation Plan

Before cutting over production traffic, verify the following against the Supabase PostgreSQL database:
1. **Connectivity:** `manage.py check --database default` and `manage.py showmigrations` show all migrations `[X]`.
2. **Authentication:** Log in via `/` using an Admin email, a Cashier staff number, and a Customer username; verify sessions persist in `django_session`.
3. **CRUD & Foreign Keys:** Create/edit a `Product` with `Category.objects.get_or_create`, update `ShopSettings`, and confirm `Product.category` FK links properly.
4. **E-commerce Order Flow:** Add item to cart -> `POST /orders/place/` -> update status to `confirmed` in `/orders/all/<pk>/` -> confirm `Product.quantity` decrements and `StockMovement(movement_type='order')` is created.
5. **POS Transaction & Atomic Rollback:** Execute `POST /POS/process/` with valid items -> verify `Sale`, `SaleItem`, `Product.quantity`, and `StockMovement(movement_type='sale')`. Also test an invalid/insufficient-stock item in a multi-item cart to confirm PostgreSQL rolls back the entire `Sale` cleanly.
6. **POS Refund Flow:** Execute `POST /POS/refund/<id>/` -> confirm `Sale.status == 'refunded'` and stock restoration.
7. **Database Permissions:** Confirm Django connects cleanly over SSL (`sslmode=require`) and RLS on Supabase `public` tables blocks anonymous PostgREST access without breaking Django queries.

---

## 2.8 Production Deployment Guide (Render.com + Supabase)

Evaluation of current deployment files (`Procfile`, `build.sh`, `ecomm/settings.py`):
- **`Procfile`:** `web: gunicorn ecomm.wsgi:application` — compatible with Render.com.
- **`build.sh`:** Runs `pip install -r requirements.txt`, `python manage.py collectstatic --noinput`, and `python manage.py migrate` — compatible with Render + Supabase **provided `DATABASE_URL` uses the IPv4-compatible Supavisor Session Pooler (`:5432`)** (since Render build/runtime environments may not reach IPv6-only Supabase Direct hosts).
- **Required Render Environment Variables:**
  - `SECRET_KEY` (new strong production key)
  - `DEBUG=False`
  - `ALLOWED_HOSTS=system-dark-luxury.onrender.com`
  - `CSRF_TRUSTED_ORIGINS=https://system-dark-luxury.onrender.com`
  - `DATABASE_URL` (Supavisor Session Pooler `:5432` with `?sslmode=require`, or Transaction Pooler `:6543` + `DIRECT_DATABASE_URL` for `build.sh` migrations)
  - `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`
- **Static & Media Files:** WhiteNoise handles `STATIC_ROOT` (`staticfiles/`) cleanly once `STATICFILES_DIRS` warning is fixed. Media uploads (`MEDIA_ROOT`) require Supabase Storage before relying on uploaded product images/logos in production on Render.
- **Connection Limits & Backups:** Set Gunicorn workers conservatively (`--workers 2 --threads 4`) to stay well within Supabase pool limits; enable Supabase automated daily backups (or scheduled `pg_dump` backups if on Free tier, since Free tier has no built-in PITR/automated backups).

---

# Document 3: System Implementation Roadmap

## 3.1 Current System Status

The repository delivers a working prototype/MVP of **ShopOS (System Dark Luxury)** covering role-based login, product catalog, session cart, online order management, a responsive dark-themed POS terminal with printable receipts, inventory movement logging, shop settings, and Chart.js reporting—currently backed by local SQLite (`db.sqlite3`).

## 3.2 Missing Functionality

1. **Automated Test Suite:** `accounts/tests.py`, `products/tests.py`, `cart/tests.py`, `orders/tests.py`, `POS/tests.py`, `inventory/tests.py`, and `reports/tests.py` are all empty.
2. **Working Password Reset UI & Email Config:** `accounts/templates/accounts/reset_password.html` is missing, `forgot_password.html` holds the wrong form, `forgot_password` builds `/accounts/reset-password/...`, and `settings.py` has no SMTP/`EMAIL_BACKEND` configuration.
3. **Online Payment Integration:** No checkout payment flow or `Payment` model exists for e-commerce orders.
4. **Supplier, Purchase & Expense Management:** Not implemented (no vendor, procurement, or expense/COGS tracking; profit reports cannot be calculated without `cost_price`).
5. **Customer Order Cancellation UI:** `orders/views.py` implements `cancel_order`, but no template renders a cancel button/form posting to `orders:cancel_order`.
6. **Persistent DB Cart Sync:** `cart.Cart` / `cart.CartItem` models exist but are disconnected due to the broken `accounts/apps.py` `ready()` indentation and session-only `cart/views.py`.

## 3.3 Technical & Security Weaknesses

- Missing role/auth guards on `products` CRUD, `inventory`, `reports`, and `admin_dashboard`/`cashier_dashboard`.
- Revenue/valuation formula bugs in `accounts/views.py` and `reports/views.py` (`Sum('order_items__price')`, `Sum('unit_price')`, `Sum('price')` omitting quantity multiplication), plus `reports.js` `ORDER_STATUS_DATA` index bug.
- Stock inflation bug on cancelling `pending` orders (`inventory/signals.py`).
- `login.html` JS error on missing `#detected-role` element; `POS/decorators.py` broken `'accounts:login'` reverse; `POS/static/pos/js/pos.js` DOM XSS via `innerHTML`.
- Ephemeral local `MEDIA_ROOT` storage and `os.path` assumptions incompatible with cloud object storage.
- `db.sqlite3` and `__pycache__/*.pyc` tracked in git.

## 3.4 Database Improvements

1. Resolve `products` migration drift (`products/apps.py` `default_auto_field` / `0004` migration).
2. Align `SaleItem.quantity`, `OrderItem.quantity`, `CartItem.quantity`, and `StockMovement.quantity`/`quantity_before`/`quantity_after` to `DecimalField` if `Product.allow_decimal` is to be supported end-to-end.
3. Replace count-based `Sale._generate_sale_number()` with a concurrency-safe generator (e.g., PostgreSQL sequence or retry/UUID suffix) and use `select_for_update()` in `POS/views.py` and `inventory/signals.py`.
4. Add missing indexes on frequently filtered date/status columns (`Sale.created_at`, `Order.created_at`, `Order.status`, `StockMovement.created_at`) and consider removing or wiring `cart_cart` / `cart_cartitem`.

## 3.5 Phased Implementation Roadmap

| Phase | Scope | Exact Target Files | Verification Gate |
| :--- | :--- | :--- | :--- |
| **Phase 0: Critical Security & Bug Fixes** | Add auth/RBAC decorators to `products`, `inventory`, `reports`, `accounts` dashboards; convert `delete_product` & `cart_remove` to POST; fix `POS/decorators.py` redirect; fix `inventory/signals.py` cancel-order stock bug; fix revenue/stock math & `reports.js`; fix `accounts/apps.py` indentation; fix `forgot_password`/`reset_password`; escape `pos.js` DOM output; fix `products/img/default.jpg` path | `products/views.py`, `inventory/views.py`, `inventory/signals.py`, `reports/views.py`, `reports/static/reports/js/reports.js`, `accounts/views.py`, `accounts/apps.py`, `accounts/templates/accounts/forgot_password.html`, `accounts/templates/accounts/reset_password.html`, `POS/decorators.py`, `POS/views.py`, `POS/static/pos/js/pos.js`, `cart/views.py` | Manual + Django test suite verifying 403/redirect for unauthorized roles, accurate revenue math, and non-inflating pending order cancellation |
| **Phase 1: Schema & Migration Alignment** | Resolve `products` `Category.id` migration drift; add `default_auto_field`; add `select_for_update()` & concurrency-safe `sale_number`; align decimal quantity fields if fractional sales are enabled | `products/apps.py`, `products/migrations/0004_*`, `POS/models.py`, `POS/views.py`, `inventory/models.py`, `orders/models.py` | `python manage.py check` (0 warnings) & `makemigrations --check --dry-run` exits `0` |
| **Phase 2: Supabase PostgreSQL Integration** | Provision Supabase project; configure `.env`, `dj-database-url`, `ssl_require=True`, pooler settings in `ecomm/settings.py`; run `migrate` on Supabase; export/import SQLite data & reset PG sequences; enable RLS on Supabase tables for Data API lockdown | `ecomm/settings.py`, `requirements.txt`, `.env.example` | All 7 validation checks in Section 2.7 pass; row counts match SQLite |
| **Phase 3: Media Storage & Production Hardening** | Configure Supabase Storage (`django-storages` + `boto3`); replace `.path`/`os.remove` with `field.delete(save=False)`; configure HTTPS/CSRF security headers & SMTP email env vars; untrack `db.sqlite3` & `__pycache__` from git; deploy on Render.com | `ecomm/settings.py`, `products/signals.py`, `accounts/views.py`, `requirements.txt`, `.gitignore` | Render build & deploy succeed; uploaded product images & shop logo persist across Render restarts |
| **Phase 4: Automated Tests & New Business Modules** | Build unit/integration tests across all 7 apps; add customer order cancellation button; implement Supplier, Purchase, Expense, and Online Payment modules as needed | `*/tests.py`, `orders/templates/orders/customer_order_list.html`, new/extended models & views | Full `manage.py test` suite passes against PostgreSQL |
