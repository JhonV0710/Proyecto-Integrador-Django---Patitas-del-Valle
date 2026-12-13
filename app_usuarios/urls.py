from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import mascota_views, perfil_views, views
from .forms_password import (
    FormularioNuevaContrasena,
    FormularioRestablecimiento,
)


urlpatterns = [
    # Registro e inicio de sesión
    path("registro/", views.registro, name="registro"),
    path("login/", views.iniciar_sesion, name="login"),
    path("logout/", views.cerrar_sesion, name="logout"),

    # Verificación del correo del registro
    path(
        "verificar-correo/<uidb64>/<token>/",
        views.verificar_correo,
        name="verificar_correo",
    ),

    # Perfil del usuario
    path("perfil/", views.perfil, name="perfil"),

    path(
        "perfil/editar/",
        perfil_views.editar_perfil,
        name="editar_perfil",
    ),

    path(
        "perfil/confirmar-correo/<str:token>/",
        perfil_views.confirmar_cambio_correo,
        name="confirmar_cambio_correo",
    ),

    # Registro y edición de mascotas
    path(
        "mascotas/nueva/",
        views.nueva_mascota,
        name="nueva_mascota",
    ),

    path(
        "mascotas/<int:mascota_id>/editar/",
        mascota_views.editar_mascota,
        name="editar_mascota",
    ),

    # ---------------------------------------------------------
    # Restablecimiento de contraseña
    # ---------------------------------------------------------

    path(
        "restablecer/",
        auth_views.PasswordResetView.as_view(
            template_name=(
                "app_usuarios/password_reset_form.html"
            ),
            email_template_name=(
                "app_usuarios/password_reset_email.txt"
            ),
            subject_template_name=(
                "app_usuarios/password_reset_subject.txt"
            ),
            form_class=FormularioRestablecimiento,
            success_url=reverse_lazy("password_reset_done"),
        ),
        name="password_reset",
    ),

    path(
        "restablecer/enviado/",
        auth_views.PasswordResetDoneView.as_view(
            template_name=(
                "app_usuarios/password_reset_done.html"
            ),
        ),
        name="password_reset_done",
    ),

    path(
        "restablecer/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name=(
                "app_usuarios/password_reset_confirm.html"
            ),
            form_class=FormularioNuevaContrasena,
            success_url=reverse_lazy(
                "password_reset_complete"
            ),
        ),
        name="password_reset_confirm",
    ),

    path(
        "restablecer/completado/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name=(
                "app_usuarios/password_reset_complete.html"
            ),
        ),
        name="password_reset_complete",
    ),
]