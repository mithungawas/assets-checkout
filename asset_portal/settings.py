import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def load_dotenv_file(path):
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key or key in os.environ:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ[key] = value


load_dotenv_file(BASE_DIR / ".env")


def env(name, default=""):
    return os.environ.get(name, default)


SECRET_KEY = env("DJANGO_SECRET_KEY", "django-insecure-change-me")
DEBUG = env("DJANGO_DEBUG", "1").lower() not in {"0", "false", "no"}
ALLOWED_HOSTS = [
    host.strip()
    for host in env("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost,testserver").split(",")
    if host.strip()
]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'asset_movement.apps.AssetMovementConfig',
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "login"

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'asset_portal.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'asset_movement.context_processors.role_flags',
            ],
        },
    },
]

WSGI_APPLICATION = 'asset_portal.wsgi.application'


# Database
DATABASES = {
    'default': {
        'ENGINE': env('APP_DB_ENGINE', 'mysql.connector.django'),
        'NAME': env('APP_DB_NAME', 'asset_movement'),
        'USER': env('APP_DB_USER', ''),
        'PASSWORD': env('APP_DB_PASSWORD', ''),
        'HOST': env('APP_DB_HOST', ''),
        'PORT': env('APP_DB_PORT', '3306'),
        'CONN_MAX_AGE': int(env('APP_DB_CONN_MAX_AGE', '0') or 0),
    }
}


# Password validation
# https://docs.djangoproject.com/en/6.0/ref/settings/#auth-password-validators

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
# https://docs.djangoproject.com/en/6.0/topics/i18n/

LANGUAGE_CODE = 'en-us'
TIME_ZONE = env('DJANGO_TIME_ZONE', 'Asia/Calcutta')

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.0/howto/static-files/

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

SNIPEIT = {
    'BASE_URL': env('SNIPEIT_BASE_URL', ''),
    'API_TOKEN': env('SNIPEIT_API_TOKEN', ''),
    'SYNC_ENABLED': env('SNIPEIT_SYNC_ENABLED', '0').lower() in {'1', 'true', 'yes'},
}

KOHA = {
    'BASE_URL': env('KOHA_BASE_URL', ''),
    'USERNAME': env('KOHA_USERNAME', ''),
    'PASSWORD': env('KOHA_PASSWORD', ''),
    'AUTH_MODE': env('KOHA_AUTH_MODE', 'basic'),
}

KOHA_DB = {
    'HOST': env('KOHA_DB_HOST', ''),
    'NAME': env('KOHA_DB_NAME', ''),
    'USER': env('KOHA_DB_USER', ''),
    'PASSWORD': env('KOHA_DB_PASSWORD', ''),
    'PORT': int(env('KOHA_DB_PORT', '3306') or 3306),
}
