# ==============================================================================
# One-Time SQLite -> Supabase PostgreSQL Migration Script
# Project: essbliuhdnabhxiljzjw (aws-1-eu-west-1)
#
# Run in PowerShell from the project root:
#   .\migrate_to_supabase.ps1
#
# This keeps your local db.sqlite3 intact for local development.
# ==============================================================================

$ErrorActionPreference = "Stop"

$ProjectRef = "essbliuhdnabhxiljzjw"
$PoolerHost = "aws-1-eu-west-1.pooler.supabase.com"
$PythonExe  = ".\venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment python not found at $PythonExe"
}

$SecurePwd = Read-Host "Enter your NEW Supabase DB password (input hidden)" -AsSecureString
$BSTR = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecurePwd)
$PlainPwd = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($BSTR)
[System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($BSTR)

if ([string]::IsNullOrWhiteSpace($PlainPwd)) {
    Write-Error "Database password cannot be empty."
}

$EncodedPwd = [Uri]::EscapeDataString($PlainPwd)
$SessionUrl = "postgresql://postgres.${ProjectRef}:${EncodedPwd}@${PoolerHost}:5432/postgres?sslmode=require"

Write-Host "`n[1/6] Backing up local db.sqlite3 -> db.sqlite3.backup ..." -ForegroundColor Cyan
Copy-Item "db.sqlite3" "db.sqlite3.backup" -Force

Write-Host "[2/6] Exporting local SQLite records -> sqlite_export.json ..." -ForegroundColor Cyan
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
$env:PYTHONUTF8 = "1"
& $PythonExe manage.py dumpdata `
    --natural-foreign --natural-primary `
    --exclude auth.permission `
    --exclude contenttypes `
    --exclude admin.logentry `
    --exclude sessions.session `
    --indent 2 -o sqlite_export.json

try {
    $env:DATABASE_URL = $SessionUrl

    Write-Host "[3/6] Checking Supabase PostgreSQL connection ..." -ForegroundColor Cyan
    & $PythonExe manage.py check --database default

    Write-Host "[4/6] Running Django migrations on Supabase PostgreSQL ..." -ForegroundColor Cyan
    & $PythonExe manage.py migrate

    Write-Host "[5/6] Importing SQLite data into Supabase PostgreSQL ..." -ForegroundColor Cyan
    & $PythonExe manage.py loaddata sqlite_export.json

    Write-Host "[6/6] Resetting PostgreSQL sequences & verifying counts ..." -ForegroundColor Cyan
    & $PythonExe manage.py sqlsequencereset accounts products cart orders POS inventory | & $PythonExe manage.py dbshell
    & $PythonExe manage.py shell -c "from django.contrib.auth import get_user_model; from accounts.models import ShopSettings; from products.models import Category, Product; from orders.models import Order, OrderItem; from POS.models import Sale, SaleItem; from inventory.models import StockMovement; print('Users:', get_user_model().objects.count(), 'Settings:', ShopSettings.objects.count(), 'Categories:', Category.objects.count(), 'Products:', Product.objects.count(), 'Orders:', Order.objects.count(), 'OrderItems:', OrderItem.objects.count(), 'Sales:', Sale.objects.count(), 'SaleItems:', SaleItem.objects.count(), 'Movements:', StockMovement.objects.count())"

    Write-Host "`nMigration to Supabase completed successfully!" -ForegroundColor Green
}
finally {
    Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
    if (Test-Path "sqlite_export.json") {
        Remove-Item "sqlite_export.json" -Force
    }
    Write-Host "Cleaned temporary export and restored local terminal to SQLite mode." -ForegroundColor Yellow
}
