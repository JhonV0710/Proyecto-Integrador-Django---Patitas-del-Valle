from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from app_catalogo.models import Producto
from app_usuarios.models import Perfil
from app_usuarios.permisos import es_administrador

from . import carrito
from .models import DetallePedido, Pedido


# ============================================================
# CARRITO DE COMPRAS
# ============================================================

@never_cache
def ver_carrito(request):
    items, total = carrito.detallar(request)

    contexto = {
        "items": items,
        "total": total,
    }

    return render(request, "app_pedidos/carrito.html", contexto)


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
        carrito.entero(request.POST.get("cantidad"), defecto=1),
    )

    ya_en_carrito = carrito.cantidad_de(request, producto.id)

    if ya_en_carrito + cantidad > producto.stock:
        disponibles = max(0, producto.stock - ya_en_carrito)

        messages.error(
            request,
            f"No hay suficiente inventario de «{producto.nombre}». "
            f"Puede agregar hasta {disponibles} unidad(es) más.",
        )

        return redirect("detalle_producto", id=producto.id)

    carrito.agregar(request, producto.id, cantidad)

    messages.success(
        request,
        f"«{producto.nombre}» se agregó al carrito.",
    )

    return redirect("ver_carrito")


@never_cache
@require_POST
def actualizar_carrito(request, id):
    producto = get_object_or_404(Producto, id=id)

    cantidad = carrito.entero(
        request.POST.get("cantidad"),
        defecto=1,
    )

    if not producto.disponible or producto.stock <= 0:
        carrito.quitar(request, producto.id)

        messages.error(
            request,
            f"«{producto.nombre}» ya no está disponible.",
        )

        return redirect("ver_carrito")

    if cantidad <= 0:
        carrito.quitar(request, producto.id)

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

    carrito.fijar(request, producto.id, cantidad)

    messages.success(request, "Carrito actualizado correctamente.")

    return redirect("ver_carrito")


@never_cache
@require_POST
def quitar_del_carrito(request, id):
    carrito.quitar(request, id)

    messages.info(request, "Producto retirado del carrito.")

    return redirect("ver_carrito")


@never_cache
@require_POST
def vaciar_carrito(request):
    carrito.vaciar(request)

    messages.info(request, "Su carrito quedó vacío.")

    return redirect("ver_carrito")


# ============================================================
# CONFIRMACIÓN DEL PEDIDO
# ============================================================

@never_cache
@login_required
def confirmar_pedido(request):
    items, total = carrito.detallar(request)

    if not items:
        messages.warning(
            request,
            "Su carrito está vacío. Agregue productos antes de confirmar.",
        )

        return redirect("lista_productos")

    # Recuperar la dirección del perfil, si existe.
    perfil = Perfil.objects.filter(usuario=request.user).first()

    datos = {
        "direccion_entrega": perfil.direccion if perfil else "",
        "metodo_pago": "CONTRAENTREGA",
        "notas": "",
    }

    errores = []

    if request.method == "POST":

        # Capturar y limpiar los datos enviados por el formulario.
        datos = {
            "direccion_entrega": request.POST.get(
                "direccion_entrega", ""
            ).strip(),

            "metodo_pago": request.POST.get(
                "metodo_pago", ""
            ).strip(),

            "notas": request.POST.get(
                "notas", ""
            ).strip(),
        }

        # Validar dirección.
        if not datos["direccion_entrega"]:
            errores.append("La dirección de entrega es obligatoria.")

        elif len(datos["direccion_entrega"]) > 200:
            errores.append(
                "La dirección no puede superar los 200 caracteres."
            )

        # Validar método de pago.
        metodos_validos = [
            codigo for codigo, nombre in Pedido.METODOS_PAGO
        ]

        if datos["metodo_pago"] not in metodos_validos:
            errores.append("Seleccione un método de pago válido.")

        # Validar notas.
        if len(datos["notas"]) > 200:
            errores.append(
                "Las notas no pueden superar los 200 caracteres."
            )

        if not errores:

            # IDs de los productos que están guardados en la sesión.
            ids_productos = [
                item["producto"].id
                for item in items
            ]

            # Aquí se calculará el total real usando los precios
            # actuales de la base de datos.
            total_confirmacion = Decimal("0.00")

            lineas_pedido = []

            # La creación del pedido, los detalles y el descuento
            # del inventario forman una sola transacción.
            with transaction.atomic():

                # select_for_update solicita bloquear las filas
                # mientras se procesa la operación en motores que
                # soportan bloqueo de filas.
                productos = (
                    Producto.objects
                    .select_for_update()
                    .filter(id__in=ids_productos)
                    .in_bulk()
                )

                # Volver a comprobar disponibilidad y stock.
                for item in items:

                    producto_id = item["producto"].id
                    cantidad = item["cantidad"]

                    producto = productos.get(producto_id)

                    if producto is None:
                        errores.append(
                            "Uno de los productos del carrito ya no existe."
                        )
                        continue

                    if not producto.disponible:
                        errores.append(
                            f"«{producto.nombre}» ya no está disponible."
                        )
                        continue

                    if cantidad <= 0:
                        errores.append(
                            f"La cantidad de «{producto.nombre}» no es válida."
                        )
                        continue

                    if cantidad > producto.stock:
                        errores.append(
                            f"Solo quedan {producto.stock} unidad(es) "
                            f"de «{producto.nombre}»."
                        )
                        continue

                    subtotal = producto.precio * cantidad
                    total_confirmacion += subtotal

                    lineas_pedido.append({
                        "producto": producto,
                        "cantidad": cantidad,
                        "nombre": producto.nombre,
                        "precio": producto.precio,
                    })

                # Solo crear el pedido si todos los productos
                # superaron las validaciones anteriores.
                if not errores:

                    pedido = Pedido.objects.create(
                        cliente=request.user,
                        direccion_entrega=datos["direccion_entrega"],
                        metodo_pago=datos["metodo_pago"],
                        notas=datos["notas"],
                        total=total_confirmacion,
                    )

                    for linea in lineas_pedido:

                        producto = linea["producto"]
                        cantidad = linea["cantidad"]

                        # Guardar una copia del nombre y del precio.
                        DetallePedido.objects.create(
                            pedido=pedido,
                            producto=producto,
                            nombre_producto=linea["nombre"],
                            precio_unitario=linea["precio"],
                            cantidad=cantidad,
                        )

                        # Descontar inventario.
                        producto.stock -= cantidad

                        producto.save(
                            update_fields=["stock"]
                        )

            # Este código se ejecuta después de que la transacción
            # terminó correctamente y solo si no hubo errores.
            if not errores:

                carrito.vaciar(request)

                messages.success(
                    request,
                    f"¡Gracias por su compra! "
                    f"Su pedido #{pedido.id} fue registrado.",
                )

                return redirect(
                    "detalle_pedido",
                    id=pedido.id,
                )

    contexto = {
        "items": items,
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
# CONSULTA DE PEDIDOS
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

    # Los administradores pueden consultar cualquier pedido.
    if es_administrador(request.user):

        pedido = get_object_or_404(
            Pedido.objects.prefetch_related("detalles"),
            id=id,
        )

    # Los clientes solo pueden consultar sus propios pedidos.
    else:

        pedido = get_object_or_404(
            Pedido.objects.prefetch_related("detalles"),
            id=id,
            cliente=request.user,
        )

    return render(
        request,
        "app_pedidos/pedido_detalle.html",
        {"pedido": pedido},
    )