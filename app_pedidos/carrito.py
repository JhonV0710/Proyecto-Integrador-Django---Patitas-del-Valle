"""
Funciones auxiliares para administrar el carrito
de compras almacenado en la sesión de Django.

El carrito guarda:
{
    "id_producto": cantidad
}

No almacena precios ni información que deba
consultarse directamente desde la base de datos.
"""

from decimal import Decimal

from app_catalogo.models import Producto


CLAVE_SESION = "carrito"


def guardar(request, carrito):
    """
    Guarda el diccionario del carrito en la sesión.
    """

    request.session[CLAVE_SESION] = carrito

    # Indicar a Django que la sesión fue modificada
    request.session.modified = True


def leer(request):
    """
    Recupera el carrito de la sesión.

    También normaliza los identificadores y cantidades
    para descartar datos inválidos.
    """

    carrito = request.session.get(CLAVE_SESION, {})

    if not isinstance(carrito, dict):
        guardar(request, {})
        return {}

    carrito_limpio = {}

    for producto_id, cantidad in carrito.items():

        try:
            identificador = int(producto_id)
            unidades = int(cantidad)

        except (TypeError, ValueError):
            continue

        if identificador > 0 and unidades > 0:
            carrito_limpio[str(identificador)] = unidades

    # Corregir la sesión si tenía información inválida
    if carrito_limpio != carrito:
        guardar(request, carrito_limpio)

    return carrito_limpio


def cantidad_de(request, producto_id):
    """
    Consulta cuántas unidades de un producto
    existen actualmente en el carrito.
    """

    carrito = leer(request)

    return carrito.get(str(producto_id), 0)


def agregar(request, producto_id, cantidad=1):
    """
    Agrega unidades a un producto existente
    en el carrito.
    """

    carrito = leer(request)

    clave = str(producto_id)

    carrito[clave] = carrito.get(clave, 0) + cantidad

    guardar(request, carrito)


def fijar(request, producto_id, cantidad):
    """
    Establece una cantidad exacta para un producto.

    Si la cantidad es cero o negativa, lo elimina.
    """

    carrito = leer(request)

    clave = str(producto_id)

    if cantidad <= 0:
        carrito.pop(clave, None)

    else:
        carrito[clave] = cantidad

    guardar(request, carrito)


def quitar(request, producto_id):
    """
    Retira completamente un producto del carrito.
    """

    fijar(request, producto_id, 0)


def vaciar(request):
    """
    Elimina todos los productos del carrito.
    """

    guardar(request, {})


def cantidad_total(request):
    """
    Devuelve la suma de todas las unidades
    almacenadas en el carrito.
    """

    carrito = leer(request)

    return sum(carrito.values())


def detallar(request):
    """
    Obtiene los productos reales de la base de datos
    y calcula sus subtotales y el total del carrito.

    Devuelve:
        items: lista de productos y cantidades.
        total: valor total de la compra.
    """

    carrito = leer(request)

    if not carrito:
        return [], Decimal("0")

    identificadores = [
        int(clave) for clave in carrito
    ]

    productos = Producto.objects.filter(
        id__in=identificadores,
        disponible=True
    ).select_related("categoria")

    productos_por_id = {
        str(producto.id): producto
        for producto in productos
    }

    # Retirar productos que ya no existen o no están disponibles
    carrito_valido = {
        clave: cantidad
        for clave, cantidad in carrito.items()
        if clave in productos_por_id
    }

    if carrito_valido != carrito:
        guardar(request, carrito_valido)

    items = []

    total = Decimal("0")

    for clave, cantidad in carrito_valido.items():

        producto = productos_por_id[clave]

        # Consultar el precio real desde la base de datos
        subtotal = producto.precio * cantidad

        items.append({
            "producto": producto,
            "cantidad": cantidad,
            "subtotal": subtotal,
        })

        total += subtotal

    return items, total


def entero(valor, defecto=1):
    """
    Intenta convertir un valor a entero.

    Si el dato no es válido, devuelve el valor
    predeterminado para evitar errores del servidor.
    """

    try:
        return int(valor)

    except (TypeError, ValueError):
        return defecto