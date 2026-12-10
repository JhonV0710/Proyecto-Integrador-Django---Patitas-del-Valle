"""
Vistas para administrar el carrito de compras.

El carrito funciona mediante sesiones, por lo que
no es necesario que el visitante tenga una cuenta.
"""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from app_catalogo.models import Producto

from . import carrito


@never_cache
def ver_carrito(request):
    """
    Muestra los productos, cantidades, subtotales
    y total del carrito.
    """

    items, total = carrito.detallar(request)

    return render(
        request,
        "app_pedidos/carrito.html",
        {
            "items": items,
            "total": total,
        }
    )


@never_cache
@require_POST
def agregar_al_carrito(request, id):
    """
    Agrega un producto al carrito.

    Comprueba que esté disponible y que la cantidad
    solicitada no supere el inventario.
    """

    producto = get_object_or_404(
        Producto,
        id=id,
        disponible=True
    )

    cantidad = max(
        1,
        carrito.entero(
            request.POST.get("cantidad"),
            defecto=1
        )
    )

    ya_en_carrito = carrito.cantidad_de(
        request,
        producto.id
    )

    if ya_en_carrito + cantidad > producto.stock:

        disponibles = max(
            0,
            producto.stock - ya_en_carrito
        )

        messages.error(
            request,
            (
                f"No hay suficiente inventario de "
                f"«{producto.nombre}». "
                f"Puede agregar hasta {disponibles} "
                f"unidad(es) más."
            )
        )

        return redirect(
            "detalle_producto",
            id=producto.id
        )

    carrito.agregar(
        request,
        producto.id,
        cantidad
    )

    messages.success(
        request,
        f"«{producto.nombre}» se agregó al carrito."
    )

    return redirect("ver_carrito")


@never_cache
@require_POST
def actualizar_carrito(request, id):
    """
    Actualiza la cantidad de un producto.

    El valor cero permite retirar el producto.
    """

    producto = get_object_or_404(
        Producto,
        id=id
    )

    cantidad = carrito.entero(
        request.POST.get("cantidad"),
        defecto=1
    )

    # Si el producto dejó de estar disponible,
    # se retira del carrito.
    if not producto.disponible or producto.stock == 0:

        carrito.quitar(request, producto.id)

        messages.error(
            request,
            f"«{producto.nombre}» ya no está disponible."
        )

        return redirect("ver_carrito")

    # Cero o negativo significa retirar el producto
    if cantidad <= 0:

        carrito.quitar(
            request,
            producto.id
        )

        messages.info(
            request,
            "Producto retirado del carrito."
        )

        return redirect("ver_carrito")

    # Validar inventario
    if cantidad > producto.stock:

        messages.error(
            request,
            (
                f"Solo hay {producto.stock} "
                f"unidad(es) de «{producto.nombre}»."
            )
        )

        return redirect("ver_carrito")

    carrito.fijar(
        request,
        producto.id,
        cantidad
    )

    messages.success(
        request,
        "Carrito actualizado correctamente."
    )

    return redirect("ver_carrito")


@never_cache
@require_POST
def quitar_del_carrito(request, id):
    """
    Retira completamente un producto del carrito.
    """

    carrito.quitar(
        request,
        id
    )

    messages.info(
        request,
        "Producto retirado del carrito."
    )

    return redirect("ver_carrito")


@never_cache
@require_POST
def vaciar_carrito(request):
    """
    Elimina todos los productos de la sesión.
    """

    carrito.vaciar(request)

    messages.info(
        request,
        "Su carrito quedó vacío."
    )

    return redirect("ver_carrito")
