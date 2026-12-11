"""
Django settings for pr_patitas project.
"""

import os
from pathlib import Path

import dj_database_url

from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured


# ==========================================================
# DIRECTORIO RAÍZ DEL PROYECTO
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent.parent


# ==========================================================
# VARIABLES DE ENTORNO
# ==========================================================

load_dotenv(BASE_DIR / ".env")


# ==========================================================
# SEGURIDAD Y ENTORNO
# ==========================================================

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise ImproperlyConfigured(
        "Falta SECRET_KEY. Configure esta variable "
        "en el archivo .env o en el entorno del servidor."
    )


# Convierte DEBUG en un valor booleano.
DEBUG = os.getenv("DEBUG", "True").strip().lower() in {
    "true",
    "1",
    "yes",
    "on",
}


# Dominios autorizados.
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "ALLOWED_HOSTS",
        "127.0.0.1,localhost"
    ).split(",")
    if host.strip()
]


# Orígenes de confianza para formularios protegidos por CSRF.
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CSRF_TRUSTED_ORIGINS",
        ""
    ).split(",")
    if origin.strip()
]


# Configuración automática del dominio de Render.
RENDER_EXTERNAL_HOSTNAME = os.getenv(
    "RENDER_EXTERNAL_HOSTNAME"
)

if RENDER_EXTERNAL_HOSTNAME:

    # Agregar el dominio público a los hosts permitidos.
    if RENDER_EXTERNAL_HOSTNAME not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

    # Autorizar el origen HTTPS de Render.
    origen_render = (
        f"https://{RENDER_EXTERNAL_HOSTNAME}"
    )

    if origen_render not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(origen_render)

    # Reconocer que las solicitudes originales utilizan HTTPS.
    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO",
        "https"
    )

    # Proteger las cookies en el sitio publicado.
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True


# ==========================================================
# APLICACIONES
# ==========================================================

INSTALLED_APPS = [
    "jazzmin",

    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "app_usuarios",
    "app_catalogo",
    "app_pedidos",
    "app_agenda",
]


# ==========================================================
# CONFIGURACIÓN JAZZMIN
# ==========================================================

JAZZMIN_SETTINGS = {
    # Identidad de Patitas del Valle
    "site_title": "Patitas del Valle | Administración",
    "site_header": "Patitas del Valle",
    "site_brand": "Patitas del Valle",
    "site_logo": "img/logo-patitas.png",
    "welcome_sign": "Bienvenido al panel de gestión",
    "copyright": "Patitas del Valle · Cali, Colombia",

    # Navegación
    "show_sidebar": True,
    "navigation_expanded": True,
    "show_ui_builder": True,
    "show_theme_chooser": True,

    # Búsqueda rápida de registros
    "search_model": [
        "app_catalogo.Producto",
        "app_catalogo.Servicio",
        "app_pedidos.Pedido",
        "app_agenda.Cita",
        "app_usuarios.Mascota",
    ],

    # Orden de los apartados del menú
    "order_with_respect_to": [
        "app_catalogo",
        "app_pedidos",
        "app_agenda",
        "app_usuarios",
        "auth",
    ],

    # Iconos
    "icons": {
        "app_catalogo.categoria": "fas fa-list",
        "app_catalogo.producto": "fas fa-box",
        "app_catalogo.servicio": "fas fa-paw",
        "app_pedidos.pedido": "fas fa-shopping-cart",
        "app_pedidos.detallepedido": "fas fa-receipt",
        "app_agenda.cita": "fas fa-calendar-check",
        "app_usuarios.perfil": "fas fa-id-card",
        "app_usuarios.mascota": "fas fa-paw",
        "auth.user": "fas fa-user",
        "auth.group": "fas fa-users",
    },

    # Organización de formularios
    "changeform_format": "horizontal_tabs",
}


JAZZMIN_UI_TWEAKS = {
    # Tema claro
    "theme": "flatly",
    "default_theme_mode": "light",

    # Colores de la marca
    "accent": "accent-orange",
    "navbar": "navbar-dark navbar-orange",
    "brand_colour": "navbar-orange",

    # Menú lateral
    "sidebar": "sidebar-dark-success",

    # Usabilidad
    "sidebar_nav_child_indent": True,
    "sidebar_nav_compact_style": True,
    "actions_sticky_top": True,
}


# ==========================================================
# MIDDLEWARE
# ==========================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",

    # WhiteNoise debe ir inmediatamente después de SecurityMiddleware.
    "whitenoise.middleware.WhiteNoiseMiddleware",

    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ==========================================================
# CONFIGURACIÓN PRINCIPAL
# ==========================================================

ROOT_URLCONF = "pr_patitas.urls"

WSGI_APPLICATION = "pr_patitas.wsgi.application"


# ==========================================================
# PLANTILLAS
# ==========================================================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",

        "DIRS": [
            BASE_DIR / "templates"
        ],

        "APP_DIRS": True,

        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",

                # Información del carrito en todas las plantillas
                "app_pedidos.context_processors.datos_carrito",
            ],
        },
    },
]


# ==========================================================
# BASE DE DATOS
# ==========================================================

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=300,
        conn_health_checks=True,
    )
}


# ==========================================================
# VALIDACIÓN DE CONTRASEÑAS
# ==========================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
]


# ==========================================================
# INTERNACIONALIZACIÓN
# ==========================================================

LANGUAGE_CODE = "es-co"

USE_THOUSAND_SEPARATOR = True

TIME_ZONE = "America/Bogota"

USE_I18N = True

USE_TZ = True


# ==========================================================
# ARCHIVOS ESTÁTICOS
# ==========================================================

STATIC_URL = "static/"

STATIC_ROOT = BASE_DIR / "staticfiles"

STATICFILES_DIRS = [
    BASE_DIR / "static",
]


# ==========================================================
# ARCHIVOS MULTIMEDIA
# ==========================================================

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# Configuración de archivos estáticos para producción.
if not DEBUG:

    STATIC_ROOT = BASE_DIR / "staticfiles"

    STORAGES = {
        "default": {
            "BACKEND": (
                "django.core.files.storage.FileSystemStorage"
            )
        },

        "staticfiles": {
            "BACKEND": (
                "whitenoise.storage."
                "CompressedManifestStaticFilesStorage"
            )
        },
    }


# ==========================================================
# CLAVES PRIMARIAS
# ==========================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ==========================================================
# AUTENTICACIÓN Y SESIONES
# ==========================================================

LOGIN_URL = "/usuarios/login/"

# Duración de la sesión: 7 días
SESSION_COOKIE_AGE = 60 * 60 * 24 * 7
