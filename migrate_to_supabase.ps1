# ==============================================================================
# One-Time SQLite -> Supabase PostgreSQL Migration Script
# Project: system_dark_luxury (aawefyzqlyzbztjynmic / eu-west-1)
#
# Run from Command Prompt (cmd.exe):
#   powershell -ExecutionPolicy Bypass -File .\migrate_to_supabase.ps1
#
# Or from PowerShell:
#   .\migrate_to_supabase.ps1
# ==============================================================================

$ErrorActionPreference = "Stop"

$DefaultProjectRef = "aawefyzqlyzbztjynmic"
$DefaultPoolerHost = "aws-1-eu-west-1.pooler.supabase.com"
$PythonExe         = ".\venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment python not found at $PythonExe"
    exit 1
}

function Invoke-DjangoStep {
    param(
        [string]$Label,
        [string[]]$PyArgs
    )
    Write-Host $Label -ForegroundColor Cyan
    & $PythonExe @PyArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Step failed (exit code $LASTEXITCODE): python $($PyArgs -join ' ')"
    }
}

Write-Host "In Supabase Dashboard -> green 'Connect' button -> Session Pooler (port 5432):" -ForegroundColor Yellow
$ProjectRef = Read-Host "Enter Project Ref [Press Enter for $DefaultProjectRef]"
if ([string]::IsNullOrWhiteSpace($ProjectRef)) { $ProjectRef = $DefaultProjectRef }

$PoolerHost = Read-Host "Enter Session Pooler Host from Connect modal (e.g. aws-0-eu-west-1.pooler.supabase.com or aws-1-eu-west-1.pooler.supabase.com) [Enter for $DefaultPoolerHost]"
if ([string]::IsNullOrWhiteSpace($PoolerHost)) { $PoolerHost = $DefaultPoolerHost }

$SecurePwd = Read-Host "Enter your Supabase DB password (input hidden)" -AsSecureString
$BSTR = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecurePwd)
$PlainPwd = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($BSTR)
[System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($BSTR)

if ([string]::IsNullOrWhiteSpace($PlainPwd)) {
    Write-Error "Database password cannot be empty."
    exit 1
}

$EncodedPwd = [Uri]::EscapeDataString($PlainPwd)
$SessionUrl = "postgresql://postgres.${ProjectRef}:${EncodedPwd}@${PoolerHost}:5432/postgres?sslmode=require"

Write-Host "`n[1/6] Backing up local db.sqlite3 -> db.sqlite3.backup ..." -ForegroundColor Cyan
Copy-Item "db.sqlite3" "db.sqlite3.backup" -Force

Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
$env:PYTHONUTF8 = "1"
Invoke-DjangoStep "[2/6] Exporting local SQLite records -> sqlite_export.json ..." @(
    "manage.py", "dumpdata",
    "--natural-foreign", "--natural-primary",
    "--exclude", "auth.permission",
    "--exclude", "contenttypes",
    "--exclude", "admin.logentry",
    "--exclude", "sessions.session",
    "--indent", "2", "-o", "sqlite_export.json"
)

try {
    $env:DATABASE_URL = $SessionUrl

    Invoke-DjangoStep "[3/6] Checking Supabase PostgreSQL connection ..." @(
        "manage.py", "check", "--database", "default"
    )

    Invoke-DjangoStep "[4/6] Running Django migrations on Supabase PostgreSQL ..." @(
        "manage.py", "migrate"
    )

    Invoke-DjangoStep "[5/6] Importing SQLite data into Supabase PostgreSQL ..." @(
        "manage.py", "loaddata", "sqlite_export.json"
    )

    Invoke-DjangoStep "[6/6] Resetting PostgreSQL sequences & verifying counts ..." @(
        "manage.py", "shell", "-c",
        "from django.apps import apps; from django.core.management.color import no_style; from django.db import connection; from django.contrib.auth import get_user_model; from accounts.models import ShopSettings; from products.models import Category, Product; from orders.models import Order, OrderItem; from POS.models import Sale, SaleItem; from inventory.models import StockMovement; sql_list = connection.ops.sequence_reset_sql(no_style(), list(apps.get_models())); cur = connection.cursor(); [cur.execute(sql) for sql in sql_list]; print('Sequences reset:', len(sql_list)); print('Users:', get_user_model().objects.count(), 'Settings:', ShopSettings.objects.count(), 'Categories:', Category.objects.count(), 'Products:', Product.objects.count(), 'Orders:', Order.objects.count(), 'OrderItems:', OrderItem.objects.count(), 'Sales:', Sale.objects.count(), 'SaleItems:', SaleItem.objects.count(), 'Movements:', StockMovement.objects.count())"
    )

    Write-Host "`nMigration to Supabase completed successfully!" -ForegroundColor Green
}
finally {
    Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
    if (Test-Path "sqlite_export.json") {
        Remove-Item "sqlite_export.json" -Force
    }
    Write-Host "Cleaned temporary export and restored local terminal to SQLite mode." -ForegroundColor Yellow
}
