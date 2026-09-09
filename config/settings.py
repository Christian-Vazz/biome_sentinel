"""
Django settings for EcoMonitor project (Restructured to Root).
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Try importing mysqlclient; fallback to PyMySQL if not present.
try:
    import MySQLdb
except ImportError:
    try:
        import pymysql
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from the root .env
load_dotenv(BASE_DIR / '.env')

# Quick-start development settings - unsuitable for production
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-default-secret-key-change-me')
DEBUG = os.getenv('DEBUG', 'True') == 'True'

allowed_hosts_raw = os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1,testserver')
ALLOWED_HOSTS = [host.strip() for host in allowed_hosts_raw.split(',') if host.strip()]
if 'testserver' not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append('testserver')
if '*' not in ALLOWED_HOSTS and DEBUG:
    ALLOWED_HOSTS.append('localhost')
    ALLOWED_HOSTS.append('127.0.0.1')
    ALLOWED_HOSTS.append('0.0.0.0')


# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'apps.core',
    'apps.dashboard',
    'apps.sensors',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'apps.core.context_processors.esp32_settings',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Database
# Modes: 'both' (MySQL and SQLite simultaneously), 'mysql' (only MySQL with SQLite failover), 'sqlite' (only SQLite)
raw_storage_mode = os.getenv('DB_STORAGE_MODE', '').strip().lower()

if raw_storage_mode:
    if raw_storage_mode in ('both', 'dual', 'all', 'mysql,sqlite', 'sqlite,mysql'):
        DB_STORAGE_MODE = 'both'
    elif raw_storage_mode in ('sqlite', 'sqlite3'):
        DB_STORAGE_MODE = 'sqlite'
    else:
        DB_STORAGE_MODE = 'mysql'
else:
    # Backwards compatibility with USE_SQLITE
    use_sqlite_legacy = os.getenv('USE_SQLITE', 'False').lower() in ('true', '1', 'yes')
    DB_STORAGE_MODE = 'sqlite' if use_sqlite_legacy else 'mysql'

sqlite_config = {
    'ENGINE': 'django.db.backends.sqlite3',
    'NAME': BASE_DIR / 'db.sqlite3',
}

mysql_config = {
    'ENGINE': 'django.db.backends.mysql',
    'NAME': os.getenv('DB_NAME', 'sentinela'),
    'USER': os.getenv('DB_USER', 'root'),
    'PASSWORD': os.getenv('DB_PASSWORD', ''),
    'HOST': os.getenv('DB_HOST', '127.0.0.1'),
    'PORT': os.getenv('DB_PORT', '3306'),
    'OPTIONS': {
        'charset': 'utf8mb4',
        'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
    }
}

if DB_STORAGE_MODE == 'sqlite':
    DATABASES = {
        'default': sqlite_config,
        'fallback': sqlite_config,
        'sqlite': sqlite_config,
    }
else:
    DATABASES = {
        'default': mysql_config,
        'fallback': sqlite_config,
        'sqlite': sqlite_config,
    }

# SQLite test override to speed up automated tests
if 'test' in sys.argv:
    DATABASES['default'] = {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
    DATABASES['fallback'] = {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
    DATABASES['sqlite'] = {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = os.getenv('TIME_ZONE', 'America/Manaus')
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ESP32 & Sensors Config (Loaded from .env)
ESP32_API_BASE_URL = os.getenv('ESP32_API_BASE_URL', 'http://192.168.1.28')
ESP32_DATA_ENDPOINT = os.getenv('ESP32_DATA_ENDPOINT', '/dados')
ESP32_TIMEOUT_SECONDS = int(os.getenv('ESP32_TIMEOUT_SECONDS', '2'))

DEFAULT_GAS_LIMIT = float(os.getenv('DEFAULT_GAS_LIMIT', '400.0'))
TEMPERATURE_ALERT_LIMIT = float(os.getenv('TEMPERATURE_ALERT_LIMIT', '30.0'))
HUMIDITY_MIN_LIMIT = float(os.getenv('HUMIDITY_MIN_LIMIT', '40.0'))

