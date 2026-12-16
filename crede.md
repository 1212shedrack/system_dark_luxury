# ==============================================================================
# VERCEL PRODUCTION ENVIRONMENT VARIABLES TEMPLATE
# NEVER put real passwords, keys, or secrets in this file (it is tracked by Git).
# Copy these variable names into:
#   Vercel Dashboard -> Your Project -> Settings -> Environment Variables
# ==============================================================================

# 1. Core Django Settings
SECRET_KEY=[GENERATE-A-RANDOM-50-CHAR-DJANGO-SECRET-KEY]
DEBUG=False
ALLOWED_HOSTS=.vercel.app
CSRF_TRUSTED_ORIGINS=https://system-dark-luxury.vercel.app

# 2. Supabase PostgreSQL (Transaction Pooler :6543 — ?pgbouncer=true is stripped automatically)
DATABASE_URL=postgresql://postgres.aawefyzqlyzbztjynmic:shedrack1212mosses@aws-1-eu-west-1.pooler.supabase.com:6543/postgres?pgbouncer=true
# Connect to Postgres via the shared session-mode pooler (used for migrations)
DIRECT_URL=postgresql://postgres.aawefyzqlyzbztjynmic:shedrack1212mosses@aws-1-eu-west-1.pooler.supabase.com:5432/postgres
DB_TRANSACTION_POOLER=True

# 3. Supabase Storage (S3-Compatible keys from Supabase Project Settings -> Storage)
SUPABASE_PROJECT_REF=aawefyzqlyzbztjynmic
SUPABASE_S3_BUCKET_NAME=media
SUPABASE_S3_REGION_NAME=eu-west-1
SUPABASE_S3_ACCESS_KEY_ID=6f3dffd3f6abbac9e98eae502a778849
SUPABASE_S3_SECRET_ACCESS_KEY=9915a0f89271892e9f78f69d139527295f0915e40d80ea4f0701b54c2f702377
SUPABASE_S3_ENDPOINT_URL=https://aawefyzqlyzbztjynmic.storage.supabase.co/storage/v1/s3

# 4. Optional SMTP Email (delete from Vercel if unused)
# EMAIL_HOST=smtp.gmail.com
# EMAIL_PORT=587
# EMAIL_USE_TLS=True
# EMAIL_HOST_USER=[YOUR-SMTP-EMAIL]
# EMAIL_HOST_PASSWORD=[YOUR-SMTP-APP-PASSWORD]
# DEFAULT_FROM_EMAIL=noreply@[YOUR-DOMAIN]
