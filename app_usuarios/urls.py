from django.urls import path

from . import views


urlpatterns = [
    path("registro/", views.registro, name="registro"),
    path("login/", views.iniciar_sesion, name="login"),
    path("logout/", views.cerrar_sesion, name="logout"),

    path(
        "verificar-correo/<uidb64>/<token>/",
        views.verificar_correo,
        name="verificar_correo",
    ),

    path("perfil/", views.perfil, name="perfil"),
    path("mascotas/nueva/", views.nueva_mascota, name="nueva_mascota"),
]