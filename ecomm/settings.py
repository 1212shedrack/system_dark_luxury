import os
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
import dj_database_url
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load local .env file when present (Render/production uses platform env vars)
load_dotenv(BASE_DIR / '.env')

DJANGO_ENV = os.environ.get('DJANGO_ENV', '').strip().lower()
if DJANGO_ENV not in ('', 'development', 'production'):
    raise ImproperlyConfigured(
        "DJANGO_ENV must be either 'development' or 'production'."
    )

# Quick-start development settings - unsuitable for production
AUTH_USER_MODEL = 'accounts.User'

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get('SECRET_KEY', 'a63baea47b9fea3d27d2189b913e54a2b84b4d30727aefdbfa98c236d1e410cf')
# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.environ.get('DEBUG', 'True') == 'True'
def env_list(name):
    return [
        item.strip()
        for item in os.environ.get(name, '').replace(',', ' ').split()
        if item.strip()
    ]


ALLOWED_HOSTS = list(dict.fromkeys([
    'system-dark-luxury.vercel.app',
    '.vercel.app',
    'system-dark-luxury.onrender.com',
    'localhost',
    '127.0.0.1',
    *env_list('ALLOWED_HOSTS'),
    *[
        os.environ.get(var, '').strip()
        for var in ('VERCEL_URL', 'VERCEL_BRANCH_URL', 'VERCEL_PROJECT_PRODUCTION_URL')
        if os.environ.get(var, '').strip()
    ],
]))
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys([
    'https://system-dark-luxury.vercel.app',
    'https://*.vercel.app',
    'https://system-dark-luxury.onrender.com',
    *env_list('CSRF_TRUSTED_ORIGINS'),
    *[
        f"https://{os.environ.get(var, '').strip()}"
        for var in ('VERCEL_URL', 'VERCEL_BRANCH_URL', 'VERCEL_PROJECT_PRODUCTION_URL')
        if os.environ.get(var, '').strip()
    ],
]))
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "products",
    "cart",
    "orders",
    "POS",
    "inventory",
    "reports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    'whitenoise.middleware.WhiteNoiseMiddleware',
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.common.BrokenLinkEmailsMiddleware",
]

ROOT_URLCONF = "ecomm.urls"
# Templates configuration
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "cart.context_processors.cart_total",
                'django.template.context_processors.debug',
                'accounts.context_processors.shop_settings',
            ],
        },
    },
]
# WSGI application
WSGI_APPLICATION = "ecomm.wsgi.application"

# Database
# Explicit DJANGO_ENV controls the database backend. The DATABASE_URL fallback
# preserves existing deployments that predate DJANGO_ENV.
DATABASE_URL = os.environ.get('DATABASE_URL', 'postgresql://postgres.aawefyzqlyzbztjynmic:Shedy1212Mosses@aws-1-eu-west-1.pooler.supabase.com:6543/postgres?pgbouncer=true').strip()
USE_PRODUCTION_DATABASE = (
    DJANGO_ENV == 'production'
    or (DJANGO_ENV == '' and bool(DATABASE_URL))
)

if DJANGO_ENV == 'development':
    DATABASE_URL = ''
    USE_PRODUCTION_DATABASE = False

if USE_PRODUCTION_DATABASE:
    if not DATABASE_URL:
        raise ImproperlyConfigured(
            'DATABASE_URL is required when DJANGO_ENV=production.'
        )
    parsed_db = urlparse(DATABASE_URL)
    db_query = dict(parse_qsl(parsed_db.query, keep_blank_values=True))
    is_pgbouncer_param = 'pgbouncer' in db_query
    db_query.pop('pgbouncer', None)
    clean_db_url = urlunparse(parsed_db._replace(query=urlencode(db_query)))

    DATABASES = {
        "default": dj_database_url.parse(
            clean_db_url,
            conn_max_age=int(os.environ.get('DB_CONN_MAX_AGE', '60')),
            conn_health_checks=True,
            ssl_require=True,
        )
    }
    # Required when connecting through Supavisor Transaction Pooler (port 6543)
    if (
        os.environ.get('DB_TRANSACTION_POOLER', 'False') == 'True'
        or is_pgbouncer_param
        or parsed_db.port == 6543
    ):
        DATABASES['default']['CONN_MAX_AGE'] = 0
        DATABASES['default']['DISABLE_SERVER_SIDE_CURSORS'] = True
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation"
        ".UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation."
        "MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation."
        "CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation."
        "NumericPasswordValidator",
    },
]

# authentication backends
AUTHENTICATION_BACKENDS = [
    'accounts.backends.EmailBackend',
    'accounts.backends.StaffNumberBackend',
    'accounts.backends.UsernameBackend',
]

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True

# Static files (CSS, JavaScript, Images)

# Static & Media files (CSS, JavaScript, Images)
MEDIA_ROOT = BASE_DIR / 'media'
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static'] if (BASE_DIR / 'static').exists() else []
WHITENOISE_USE_FINDERS = True

SUPABASE_PROJECT_REF = os.environ.get('SUPABASE_PROJECT_REF', 'aawefyzqlyzbztjynmic').strip()
SUPABASE_S3_BUCKET_NAME = os.environ.get('SUPABASE_S3_BUCKET_NAME', 'media').strip()
SUPABASE_S3_ACCESS_KEY_ID = os.environ.get('SUPABASE_S3_ACCESS_KEY_ID', '6f3dffd3f6abbac9e98eae502a778849').strip()
SUPABASE_S3_SECRET_ACCESS_KEY = os.environ.get('SUPABASE_S3_SECRET_ACCESS_KEY', '9915a0f89271892e9f78f69d139527295f0915e40d80ea4f0701b54c2f702377').strip()
SUPABASE_S3_ENDPOINT_URL = os.environ.get(
    'SUPABASE_S3_ENDPOINT_URL',
    'https://aawefyzqlyzbztjynmic.storage.supabase.co/storage/v1/s3',
).strip()
if SUPABASE_PROJECT_REF and not SUPABASE_S3_ENDPOINT_URL:
    SUPABASE_S3_ENDPOINT_URL = (
        f"https://{SUPABASE_PROJECT_REF}.supabase.co/storage/v1/s3"
    )
SUPABASE_S3_REGION_NAME = os.environ.get('SUPABASE_S3_REGION_NAME', 'eu-west-1').strip()

USE_PRODUCTION_STORAGE = (
    DJANGO_ENV == 'production'
    or (DJANGO_ENV == '' and bool(DATABASE_URL))
)

if USE_PRODUCTION_STORAGE:
    required_supabase_storage = {
        'SUPABASE_S3_BUCKET_NAME': SUPABASE_S3_BUCKET_NAME,
        'SUPABASE_S3_ACCESS_KEY_ID': SUPABASE_S3_ACCESS_KEY_ID,
        'SUPABASE_S3_SECRET_ACCESS_KEY': SUPABASE_S3_SECRET_ACCESS_KEY,
        'SUPABASE_S3_ENDPOINT_URL': SUPABASE_S3_ENDPOINT_URL,
    }
    missing_supabase_storage = [
        name for name, value in required_supabase_storage.items() if not value
    ]
    if missing_supabase_storage:
        raise ImproperlyConfigured(
            'Missing production Supabase Storage variables: '
            + ', '.join(missing_supabase_storage)
        )

    s3_options = {
        'access_key': SUPABASE_S3_ACCESS_KEY_ID,
        'secret_key': SUPABASE_S3_SECRET_ACCESS_KEY,
        'bucket_name': SUPABASE_S3_BUCKET_NAME,
        'region_name': SUPABASE_S3_REGION_NAME,
        'endpoint_url': SUPABASE_S3_ENDPOINT_URL,
        'addressing_style': 'path',
        'signature_version': 's3v4',
        'default_acl': None,
        'file_overwrite': False,
        'querystring_auth': False,
    }
    if SUPABASE_PROJECT_REF:
        s3_options['custom_domain'] = (
            f"{SUPABASE_PROJECT_REF}.supabase.co/storage/v1/object/public/"
            f"{SUPABASE_S3_BUCKET_NAME}"
        )
        MEDIA_URL = (
            f"https://{SUPABASE_PROJECT_REF}.supabase.co/storage/v1/object/public/"
            f"{SUPABASE_S3_BUCKET_NAME}/"
        )
    else:
        MEDIA_URL = '/media/'

    DEFAULT_STORAGE_CONFIG = {
        'BACKEND': 'storages.backends.s3.S3Storage',
        'OPTIONS': s3_options,
    }
else:
    MEDIA_URL = '/media/'
    DEFAULT_STORAGE_CONFIG = {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
        'OPTIONS': {
            'location': MEDIA_ROOT,
            'base_url': MEDIA_URL,
        },
    }

STORAGES = {
    'default': DEFAULT_STORAGE_CONFIG,
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}

# Email configuration
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
if EMAIL_HOST:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
    EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'True') == 'True'
    EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
    EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
else:
    EMAIL_BACKEND = os.environ.get(
        'EMAIL_BACKEND',
        'django.core.mail.backends.console.EmailBackend'
        if DEBUG
        else 'django.core.mail.backends.smtp.EmailBackend',
    )

DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'noreply@shopos.local')

# Production HTTPS & Cookie Security (active when DEBUG=False on Render)
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = os.environ.get('SECURE_SSL_REDIRECT', 'True') == 'True'
