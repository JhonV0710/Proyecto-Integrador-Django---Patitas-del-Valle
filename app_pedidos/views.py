from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from app_agenda.models import Cita
from app_catalogo.models import Producto
from app_usuarios.models import Perfil
from app_usuarios.permisos import es_administrador

from . import carrito
from .models import DetallePedido, Pedido


# ============================================================
# CONSULTAR EL CARRITO
# ============================================================

@never_cache
def ver_carrito(request):
    items, total_productos = carrito.detallar(request)

    items_servicios, total_servicios = (
        carrito.detallar_citas(request)
    )

    total = total_productos + total_servicios

    contexto = {
        "items": items,
        "items_servicios": items_servicios,
        "total_productos": total_productos,
        "total_servicios": total_servicios,
        "total": total,
        "total_general": total,
    }

    return render(
        request,
        "app_pedidos/carrito.html",
        contexto,
    )


# ============================================================
# AGREGAR PRODUCTOS
# ============================================================

@never_cache
@require_POST
def agregar_al_carrito(request, id):
    producto = get_object_or_404(
        Producto,
        id=id,
        disponible=True,
    )

    cantidad = max(
        1,
        carrito.entero(
            request.POST.get("cantidad"),
            defecto=1,
        ),
    )

    ya_en_carrito = carrito.cantidad_de(
        request,
        producto.id,
    )

    if ya_en_carrito + cantidad > producto.stock:
        disponibles = max(
            0,
            producto.stock - ya_en_carrito,
        )

        messages.error(
            request,
            f"No hay suficiente inventario de «{producto.nombre}». "
            f"Puede agregar hasta {disponibles} unidad(es) más.",
        )

        return redirect(
            "detalle_producto",
            id=producto.id,
        )

    carrito.agregar(
        request,
        producto.id,
        cantidad,
    )

    messages.success(
        request,
        f"«{producto.nombre}» se agregó al carrito.",
    )

    return redirect("ver_carrito")


# ============================================================
# ACTUALIZAR PRODUCTOS
# ============================================================

@never_cache
@require_POST
def actualizar_carrito(request, id):
    producto = get_object_or_404(
        Producto,
        id=id,
    )

    cantidad = carrito.entero(
        request.POST.get("cantidad"),
        defecto=1,
    )

    if not producto.disponible or producto.stock <= 0:
        carrito.quitar(
            request,
            producto.id,
        )

        messages.error(
            request,
            f"«{producto.nombre}» ya no está disponible.",
        )

        return redirect("ver_carrito")

    if cantidad <= 0:
        carrito.quitar(
            request,
            producto.id,
        )

        messages.info(
            request,
            f"«{producto.nombre}» fue retirado del carrito.",
        )

        return redirect("ver_carrito")

    if cantidad > producto.stock:
        messages.error(
            request,
            f"Solo hay {producto.stock} unidad(es) de "
            f"«{producto.nombre}» disponibles.",
        )

        return redirect("ver_carrito")

    carrito.fijar(
        request,
        producto.id,
        cantidad,
    )

    messages.success(
        request,
        "Carrito actualizado correctamente.",
    )

    return redirect("ver_carrito")


# ============================================================
# QUITAR PRODUCTOS
# ============================================================

@never_cache
@require_POST
def quitar_del_carrito(request, id):
    carrito.quitar(
        request,
        id,
    )

    messages.info(
        request,
        "Producto retirado del carrito.",
    )

    return redirect("ver_carrito")


# ============================================================
# QUITAR SERVICIOS Y CANCELAR SUS CITAS
# ============================================================

@never_cache
@login_required
@require_POST
def quitar_cita_del_carrito(request, id):
    """
    Retira una cita del carrito y cancela automáticamente
    la reserva correspondiente.

    Solo permite operar sobre citas del usuario que estén
    solicitadas o confirmadas y que no pertenezcan a un pedido.
    """

    citas_en_carrito = carrito.leer_citas(request)

    if id not in citas_en_carrito:
        messages.warning(
            request,
            "Este servicio ya no se encuentra en su carrito.",
        )

        return redirect("ver_carrito")

    with transaction.atomic():

        cita = get_object_or_404(
            Cita.objects.select_for_update(
                of=("self",)
            ).select_related(
                "servicio"
            ),
            id=id,
            cliente=request.user,
            estado__in=("SOLICITADA", "CONFIRMADA"),
            detalle_pedido__isnull=True,
        )

        cita.estado = "CANCELADA"

        cita.save(
            update_fields=["estado"]
        )

    carrito.quitar_cita(
        request,
        cita.id,
    )

    messages.success(
        request,
        f"El servicio «{cita.servicio.nombre}» fue retirado "
        "del carrito y la cita fue cancelada correctamente.",
    )

    return redirect("ver_carrito")


# ============================================================
# VACIAR EL CARRITO
# ============================================================

@never_cache
@require_POST
def vaciar_carrito(request):
    """
    Vacía productos y servicios.

    Las citas pendientes incluidas en el carrito también
    se cancelan. Las citas que ya pertenecen a pedidos
    nunca se modifican.
    """

    citas_en_carrito = carrito.leer_citas(request)

    if citas_en_carrito and not request.user.is_authenticated:
        messages.warning(
            request,
            "Inicie sesión para vaciar el carrito porque contiene "
            "citas de servicios que deben cancelarse.",
        )

        return redirect("ver_carrito")

    cantidad_citas_canceladas = 0

    if citas_en_carrito:

        with transaction.atomic():

            citas_pendientes = (
                Cita.objects
                .filter(
                    id__in=citas_en_carrito,
                    cliente=request.user,
                    estado__in=("SOLICITADA", "CONFIRMADA"),
                    detalle_pedido__isnull=True,
                )
            )

            cantidad_citas_canceladas = (
                citas_pendientes.update(
                    estado="CANCELADA"
                )
            )

    carrito.vaciar(request)

    if cantidad_citas_canceladas:
        messages.success(
            request,
            f"Carrito vaciado correctamente. "
            f"También se cancelaron "
            f"{cantidad_citas_canceladas} cita(s) de servicios.",
        )
    else:
        messages.info(
            request,
            "Su carrito quedó vacío.",
        )

    return redirect("ver_carrito")


# ============================================================
# CONFIRMAR PEDIDO
# ============================================================

@never_cache
@login_required
def confirmar_pedido(request):
    items, total_productos = carrito.detallar(request)

    items_servicios, total_servicios = (
        carrito.detallar_citas(request)
    )

    total = total_productos + total_servicios

    if not items and not items_servicios:
        messages.warning(
            request,
            "Su carrito está vacío. Agregue productos "
            "o agende un servicio antes de continuar.",
        )

        return redirect("lista_productos")

    perfil = Perfil.objects.filter(
        usuario=request.user
    ).first()

    datos = {
        "direccion_entrega": (
            perfil.direccion if perfil else ""
        ),
        "metodo_pago": "CONTRAENTREGA",
        "notas": "",
    }

    errores = []

    if request.method == "POST":
        datos = {
            "direccion_entrega": request.POST.get(
                "direccion_entrega",
                "",
            ).strip(),
            "metodo_pago": request.POST.get(
                "metodo_pago",
                "",
            ).strip(),
            "notas": request.POST.get(
                "notas",
                "",
            ).strip(),
        }

        if items and not datos["direccion_entrega"]:
            errores.append(
                "La dirección de entrega es obligatoria."
            )

        elif len(datos["direccion_entrega"]) > 200:
            errores.append(
                "La dirección no puede superar los 200 caracteres."
            )

        metodos_validos = [
            codigo
            for codigo, nombre in Pedido.METODOS_PAGO
        ]

        if datos["metodo_pago"] not in metodos_validos:
            errores.append(
                "Seleccione un método de pago válido."
            )

        if len(datos["notas"]) > 200:
            errores.append(
                "Las notas no pueden superar los 200 caracteres."
            )

        if not errores:
            ids_productos = [
                item["producto"].id
                for item in items
            ]

            ids_citas = [
                item["cita"].id
                for item in items_servicios
            ]

            total_confirmacion = Decimal("0.00")

            lineas_productos = []
            lineas_servicios = []

            try:
                with transaction.atomic():

                    # VALIDAR PRODUCTOS
                    productos = (
                        Producto.objects
                        .select_for_update()
                        .filter(id__in=ids_productos)
                        .in_bulk()
                    )

                    for item in items:
                        producto_id = item["producto"].id
                        cantidad = item["cantidad"]

                        producto = productos.get(producto_id)

                        if producto is None:
                            errores.append(
                                "Uno de los productos del carrito "
                                "ya no existe."
                            )
                            continue

                        if not producto.disponible:
                            errores.append(
                                f"«{producto.nombre}» ya no está disponible."
                            )
                            continue

                        if cantidad <= 0:
                            errores.append(
                                f"La cantidad de «{producto.nombre}» "
                                "no es válida."
                            )
                            continue

                        if cantidad > producto.stock:
                            errores.append(
                                f"Solo quedan {producto.stock} unidad(es) "
                                f"de «{producto.nombre}» disponibles."
                            )
                            continue

                        subtotal = producto.precio * cantidad
                        total_confirmacion += subtotal

                        lineas_productos.append({
                            "producto": producto,
                            "cantidad": cantidad,
                            "nombre": producto.nombre,
                            "precio": producto.precio,
                        })

                    # VALIDAR CITAS
                    citas = (
                        Cita.objects
                        .select_for_update(
                            of=("self",)
                        )
                        .filter(
                            id__in=ids_citas,
                            cliente=request.user,
                            estado__in=(
                                "SOLICITADA",
                                "CONFIRMADA",
                            ),
                            detalle_pedido__isnull=True,
                        )
                        .select_related(
                            "servicio",
                            "mascota",
                        )
                    )

                    citas_por_id = {
                        cita.id: cita
                        for cita in citas
                    }

                    if len(citas_por_id) != len(ids_citas):
                        errores.append(
                            "Una de las citas ya no está disponible "
                            "para incluirse en el pedido. "
                            "Actualice su carrito."
                        )

                    for cita in citas_por_id.values():
                        subtotal = cita.precio_servicio
                        total_confirmacion += subtotal

                        lineas_servicios.append({
                            "cita": cita,
                            "nombre": (
                                f"Servicio: {cita.servicio.nombre}"
                            ),
                            "precio": cita.precio_servicio,
                        })

                    # CREAR PEDIDO
                    if not errores:
                        pedido = Pedido.objects.create(
                            cliente=request.user,
                            direccion_entrega=(
                                datos["direccion_entrega"]
                                if items
                                else ""
                            ),
                            metodo_pago=datos["metodo_pago"],
                            notas=datos["notas"],
                            total=total_confirmacion,
                        )

                        # GUARDAR PRODUCTOS
                        for linea in lineas_productos:
                            producto = linea["producto"]

                            DetallePedido.objects.create(
                                pedido=pedido,
                                producto=producto,
                                cita=None,
                                nombre_producto=linea["nombre"],
                                precio_unitario=linea["precio"],
                                cantidad=linea["cantidad"],
                            )

                            producto.stock -= linea["cantidad"]

                            producto.save(
                                update_fields=["stock"]
                            )

                        # GUARDAR SERVICIOS
                        for linea in lineas_servicios:
                            cita = linea["cita"]

                            DetallePedido.objects.create(
                                pedido=pedido,
                                producto=None,
                                cita=cita,
                                nombre_producto=linea["nombre"],
                                precio_unitario=linea["precio"],
                                cantidad=1,
                            )

            except IntegrityError:
                errores.append(
                    "No fue posible completar el pedido porque "
                    "alguno de sus productos o servicios ya está "
                    "asociado a otra operación. Actualice el carrito."
                )

            else:
                if not errores:
                    carrito.vaciar(request)

                    messages.success(
                        request,
                        f"¡Gracias por su compra! "
                        f"Su pedido #{pedido.id} fue registrado "
                        "correctamente.",
                    )

                    return redirect(
                        "detalle_pedido",
                        id=pedido.id,
                    )

    contexto = {
        "items": items,
        "items_servicios": items_servicios,
        "total_productos": total_productos,
        "total_servicios": total_servicios,
        "total": total,
        "datos": datos,
        "errores": errores,
        "metodos_pago": Pedido.METODOS_PAGO,
    }

    return render(
        request,
        "app_pedidos/confirmar.html",
        contexto,
    )


# ============================================================
# CONSULTAR PEDIDOS
# ============================================================

@never_cache
@login_required
def mis_pedidos(request):
    pedidos = (
        Pedido.objects
        .filter(cliente=request.user)
        .order_by("-creado_en")
    )

    return render(
        request,
        "app_pedidos/mis_pedidos.html",
        {"pedidos": pedidos},
    )


@never_cache
@login_required
def detalle_pedido(request, id):
    consultas = Pedido.objects.prefetch_related(
        "detalles__producto",
        "detalles__cita__servicio",
        "detalles__cita__mascota",
    )

    if es_administrador(request.user):
        pedido = get_object_or_404(
            consultas,
            id=id,
        )
    else:
        pedido = get_object_or_404(
            consultas,
            id=id,
            cliente=request.user,
        )

    return render(
        request,
        "app_pedidos/pedido_detalle.html",
        {"pedido": pedido},
    )
