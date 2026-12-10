from django.urls import path

from . import views


urlpatterns = [

    # Consultar carrito
    path(
        "carrito/",
        views.ver_carrito,
        name="ver_carrito"
    ),

    # Agregar producto
    path(
        "carrito/agregar/<int:id>/",
        views.agregar_al_carrito,
        name="agregar_al_carrito"
    ),

    # Actualizar cantidad
    path(
        "carrito/actualizar/<int:id>/",
        views.actualizar_carrito,
        name="actualizar_carrito"
    ),

    # Quitar producto
    path(
        "carrito/quitar/<int:id>/",
        views.quitar_del_carrito,
        name="quitar_del_carrito"
    ),

    # Vaciar carrito
    path(
        "carrito/vaciar/",
        views.vaciar_carrito,
        name="vaciar_carrito"
    ),

]