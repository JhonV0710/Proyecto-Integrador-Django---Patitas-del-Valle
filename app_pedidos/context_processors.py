from .carrito import cantidad_total


def datos_carrito(request):
    """
    Permite consultar la cantidad de productos
    del carrito desde cualquier plantilla.
    """

    return {
        "carrito_cantidad": cantidad_total(request)
    }