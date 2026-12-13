"""
Funciones auxiliares para administrar el carrito almacenado
en la sesión de Django.

El carrito contiene dos colecciones:

- carrito: identificadores de productos y cantidades.
- carrito_citas: identificadores de citas de servicios.

Los precios siempre se consultan desde los modelos de Django.
"""

from decimal import Decimal

from app_catalogo.models import Producto


CLAVE_SESION = "carrito"
CLAVE_CITAS = "carrito_citas"


# ============================================================
# PRODUCTOS
# ============================================================

def guardar(request, carrito):
    """Guarda los productos en la sesión."""

    request.session[CLAVE_SESION] = carrito
    request.session.modified = True


def leer(request):
    """Recupera y normaliza los productos del carrito."""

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

    if carrito_limpio != carrito:
        guardar(request, carrito_limpio)

    return carrito_limpio


def cantidad_de(request, producto_id):
    """Consulta las unidades de un producto."""

    carrito = leer(request)

    return carrito.get(str(producto_id), 0)


def agregar(request, producto_id, cantidad=1):
    """Agrega unidades de un producto."""

    carrito = leer(request)
    clave = str(producto_id)

    carrito[clave] = carrito.get(clave, 0) + cantidad

    guardar(request, carrito)


def fijar(request, producto_id, cantidad):
    """Establece una cantidad exacta."""

    carrito = leer(request)
    clave = str(producto_id)

    if cantidad <= 0:
        carrito.pop(clave, None)
    else:
        carrito[clave] = cantidad

    guardar(request, carrito)


def quitar(request, producto_id):
    """Retira un producto."""

    fijar(request, producto_id, 0)


# ============================================================
# CITAS Y SERVICIOS
# ============================================================

def guardar_citas(request, citas):
    """Guarda los identificadores de las citas en la sesión."""

    request.session[CLAVE_CITAS] = citas
    request.session.modified = True


def leer_citas(request):
    """Recupera y normaliza los identificadores de las citas."""

    citas = request.session.get(CLAVE_CITAS, [])

    if not isinstance(citas, (list, tuple)):
        guardar_citas(request, [])
        return []

    citas_limpias = []
    identificadores_vistos = set()

    for cita_id in citas:
        try:
            identificador = int(cita_id)
        except (TypeError, ValueError):
            continue

        if identificador > 0 and identificador not in identificadores_vistos:
            citas_limpias.append(identificador)
            identificadores_vistos.add(identificador)

    if citas_limpias != list(citas):
        guardar_citas(request, citas_limpias)

    return citas_limpias


def agregar_cita(request, cita_id):
    """
    Agrega una cita propia al carrito.

    No permite añadir citas canceladas, realizadas,
    pertenecientes a otros usuarios o ya incluidas
    en un pedido.
    """

    if not request.user.is_authenticated:
        return False

    from app_agenda.models import Cita

    cita_valida = (
        Cita.objects.filter(
            id=cita_id,
            cliente=request.user,
            estado__in=("SOLICITADA", "CONFIRMADA"),
            detalle_pedido__isnull=True,
        ).exists()
    )

    if not cita_valida:
        return False

    citas = leer_citas(request)

    if cita_id not in citas:
        citas.append(cita_id)
        guardar_citas(request, citas)

    return True


def quitar_cita(request, cita_id):
    """Retira una cita del carrito."""

    citas = leer_citas(request)

    citas = [
        identificador
        for identificador in citas
        if identificador != int(cita_id)
    ]

    guardar_citas(request, citas)


def detallar_citas(request):
    """
    Consulta las citas reales del cliente y calcula
    el total de los servicios.

    Solo muestra citas solicitadas o confirmadas
    que todavía no pertenecen a un pedido.
    """

    if not request.user.is_authenticated:
        return [], Decimal("0.00")

    from app_agenda.models import Cita

    citas_sesion = leer_citas(request)

    if not citas_sesion:
        return [], Decimal("0.00")

    citas = (
        Cita.objects.filter(
            id__in=citas_sesion,
            cliente=request.user,
            estado__in=("SOLICITADA", "CONFIRMADA"),
            detalle_pedido__isnull=True,
        )
        .select_related("servicio", "mascota")
        .order_by("fecha_hora")
    )

    citas_validas = []
    items = []
    total = Decimal("0.00")

    for cita in citas:
        citas_validas.append(cita.id)

        subtotal = cita.precio_servicio

        items.append({
            "cita": cita,
            "cantidad": 1,
            "subtotal": subtotal,
        })

        total += subtotal

    # Retirar automáticamente citas canceladas, inexistentes
    # o que ya fueron incluidas en otro pedido.
    if set(citas_validas) != set(citas_sesion):
        guardar_citas(request, citas_validas)

    return items, total


# ============================================================
# CONSULTA DE PRODUCTOS
# ============================================================

def detallar(request):
    """
    Consulta los productos reales y calcula sus subtotales.
    """

    carrito = leer(request)

    if not carrito:
        return [], Decimal("0.00")

    identificadores = [
        int(clave) for clave in carrito
    ]

    productos = (
        Producto.objects.filter(
            id__in=identificadores,
            disponible=True,
        )
        .select_related("categoria")
    )

    productos_por_id = {
        str(producto.id): producto
        for producto in productos
    }

    carrito_valido = {
        clave: cantidad
        for clave, cantidad in carrito.items()
        if clave in productos_por_id
    }

    if carrito_valido != carrito:
        guardar(request, carrito_valido)

    items = []
    total = Decimal("0.00")

    for clave, cantidad in carrito_valido.items():

        producto = productos_por_id[clave]

        subtotal = producto.precio * cantidad

        items.append({
            "producto": producto,
            "cantidad": cantidad,
            "subtotal": subtotal,
        })

        total += subtotal

    return items, total


# ============================================================
# OPERACIONES GENERALES
# ============================================================

def vaciar(request):
    """Vacía tanto los productos como los servicios."""

    guardar(request, {})
    guardar_citas(request, [])


def cantidad_total(request):
    """
    Cuenta las unidades de productos y las citas
    incorporadas al carrito.
    """

    cantidad_productos = sum(
        leer(request).values()
    )

    cantidad_citas = len(
        leer_citas(request)
    )

    return cantidad_productos + cantidad_citas


def entero(valor, defecto=1):
    """Convierte un valor a entero de forma segura."""

    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto
