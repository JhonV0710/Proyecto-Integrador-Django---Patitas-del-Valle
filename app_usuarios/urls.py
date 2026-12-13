from django.urls import path

from . import mascota_views, perfil_views, views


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
]