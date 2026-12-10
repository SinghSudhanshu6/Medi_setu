"""
Django settings for MediSetu — SIH 2026.
AI-Powered Pre-Consultation Clinical History & Document Intelligence Platform.
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = 'dev-only-secret-key-change-before-any-real-deployment'

DEBUG = True

ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # MediSetu apps
    'accounts',
    'visits',
    'casesheet',
    'chatassistant',
    'documents',
    'prescriptions',
    'pharmacy',
    'qraccess',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',  # EN/HI language switching
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'accounts.middleware.ActivatePreferredLanguageMiddleware',  # UI follows User.preferred_language, not just the login-page cookie
    'accounts.middleware.ForcePasswordChangeMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'medisetu.urls'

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
                'accounts.context_processors.patient_nav_visit',
            ],
        },
    },
]

WSGI_APPLICATION = 'medisetu.wsgi.application'
ASGI_APPLICATION = 'medisetu.asgi.application'

# SQLite for the demo — swap to PostgreSQL before real deployment (see blueprint Section 6/8)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en'
LANGUAGES = [
    ('en', 'English'),
    ('hi', 'Hindi'),
    ('mr', 'Marathi'),
    ('bn', 'Bengali'),
]
LOCALE_PATHS = [BASE_DIR / 'locale']
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'accounts:dashboard_router'
LOGOUT_REDIRECT_URL = 'accounts:login'

# ---------------------------------------------------------------------------
# MediSetu-specific settings
# ---------------------------------------------------------------------------

# Path to the tesseract binary. On most Linux dev boxes `sudo apt install
# tesseract-ocr` puts it on PATH already, so this can stay None. Set it
# explicitly on Windows, e.g. r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSERACT_CMD = None

# How long a QRAccessGrant (consent-first, ABDM-style data access) stays
# valid before it auto-expires. Blueprint Section 2/8.
QR_GRANT_VALIDITY_HOURS = 24

# How long a receptionist-issued patient login QR (token slip) stays valid
# before it auto-expires. It's also single-use — consumed the moment it's
# scanned, whichever comes first.
QR_LOGIN_VALIDITY_HOURS = 24

# Red-flag keyword combinations checked by chatassistant.bot_logic.
# Blueprint Section 4, Priority 3.
RED_FLAG_RULES = [
    {'all_of': ['chest pain', 'breathlessness']},
    {'all_of': ['chest pain', 'sweating']},
    {'any_of': ['severe bleeding', 'unconscious', 'not breathing', 'seizure']},
    {'all_of': ['fever', 'stiff neck']},
    {'all_of': ['abdominal pain', 'vomiting blood']},
]
