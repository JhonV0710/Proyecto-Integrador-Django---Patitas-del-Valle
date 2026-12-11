
"""
Django settings for pr_patitas project.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured


# Directorio raíz del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Cargar variables locales
load_dotenv(BASE_DIR / ".env")


# Seguridad y entorno
SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise ImproperlyConfigured(
        "No se encontró SECRET_KEY. Configure el archivo .env."
    )

DEBUG = os.getenv("DEBUG", "True").lower() in {
    "true",
    "1",
    "yes",
    "on",
}

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "ALLOWED_HOSTS",
        "127.0.0.1,localhost"
    ).split(",")
    if host.strip()
]


# Aplicaciones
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

    # Iconos para identificar los módulos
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

    # Organización de los formularios
    "changeform_format": "horizontal_tabs",
}


JAZZMIN_UI_TWEAKS = {
    # Tema claro y limpio
    "theme": "flatly",
    "default_theme_mode": "light",

    # Acentos naranjas para relacionarlo con la marca
    "accent": "accent-orange",
    "navbar": "navbar-dark navbar-orange",
    "brand_colour": "navbar-orange",

    # Menú lateral oscuro con contraste
    "sidebar": "sidebar-dark-success",

    # Mejoras de usabilidad
    "sidebar_nav_child_indent": True,
    "sidebar_nav_compact_style": True,
    "actions_sticky_top": True,
}


# Middleware
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# Configuración principal
ROOT_URLCONF = "pr_patitas.urls"

WSGI_APPLICATION = "pr_patitas.wsgi.application"


# Plantillas
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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


# Base de datos
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}


# Validación de contraseñas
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


# Internacionalización
LANGUAGE_CODE = "es-co"

USE_THOUSAND_SEPARATOR = True

TIME_ZONE = "America/Bogota"

USE_I18N = True

USE_TZ = True


# Archivos estáticos
STATIC_URL = "static/"
STATICFILES_DIRS = [
    BASE_DIR / "static",
]


# Archivos multimedia
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"


# Claves primarias predeterminadas
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Configuración de autenticación y sesiones
LOGIN_URL = "/usuarios/login/"

# Duración de la sesión: 7 días
SESSION_COOKIE_AGE = 60 * 60 * 24 * 7

