from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota
from app_pedidos import carrito as carrito_pedidos

from .models import Cita


# ============================================================
# REGLAS DEL HORARIO DE ATENCIÓN
# ============================================================

HORA_APERTURA = 8
HORA_CIERRE = 17
DIA_CERRADO = 6

ANTICIPACION_MINIMA = 1
INTERVALOS_PERMITIDOS = (0, 30)


# ============================================================
# VALIDACIÓN DE CITAS
# ============================================================

def validar_cita(servicio, mascota, fecha_texto):
    """Valida los datos necesarios para solicitar una cita."""

    errores = []

    if mascota is None:
        errores.append("Seleccione una de sus mascotas.")

    try:
        fecha_naive = datetime.strptime(
            fecha_texto,
            "%Y-%m-%dT%H:%M",
        )

    except (TypeError, ValueError):
        errores.append("Indique una fecha y hora válidas.")
        return None, errores

    fecha_hora = timezone.make_aware(
        fecha_naive,
        timezone.get_current_timezone(),
    )

    anticipacion = timedelta(hours=ANTICIPACION_MINIMA)

    if fecha_hora < timezone.now() + anticipacion:
        errores.append(
            "La cita debe programarse con al menos "
            "una hora de anticipación."
        )

    if fecha_hora.weekday() == DIA_CERRADO:
        errores.append(
            "No atendemos los domingos. "
            "Elija un día de lunes a sábado."
        )

    if not (HORA_APERTURA <= fecha_hora.hour < HORA_CIERRE):
        errores.append(
            "El horario de atención es de 8:00 a. m. "
            "a 5:00 p. m."
        )

    if fecha_hora.minute not in INTERVALOS_PERMITIDOS:
        errores.append(
            "Las citas se programan en punto o y media "
            "(por ejemplo, 9:00 o 9:30)."
        )

    if servicio is not None:

        cupo_ocupado = (
            Cita.objects.filter(
                servicio=servicio,
                fecha_hora=fecha_hora,
            )
            .exclude(estado="CANCELADA")
            .exists()
        )

        if cupo_ocupado:
            errores.append(
                "Ese horario ya está reservado para este servicio. "
                "Elija otro."
            )

    if errores:
        return None, errores

    return fecha_hora, errores


# ============================================================
# AGENDAR UN SERVICIO
# ============================================================

@never_cache
@login_required
def agendar(request, servicio_id):

    servicio = get_object_or_404(
        Servicio,
        id=servicio_id,
        activo=True,
    )

    mascotas = Mascota.objects.filter(
        propietario=request.user
    )

    if not mascotas.exists():

        messages.warning(
            request,
            "Para agendar un servicio primero registre a su mascota.",
        )

        return redirect("nueva_mascota")

    errores = []

    datos = {
        "mascota": "",
        "fecha": "",
        "hora": "",
        "observaciones": "",
    }

    if request.method == "POST":

        datos = {
            "mascota": request.POST.get("mascota", ""),
            "fecha": request.POST.get("fecha", ""),
            "hora": request.POST.get("hora", ""),
            "observaciones": request.POST.get(
                "observaciones", ""
            ).strip(),
        }

        fecha_texto = (
            f"{datos['fecha']}T{datos['hora']}"
            if datos["fecha"] and datos["hora"]
            else ""
        )

        if len(datos["observaciones"]) > 200:
            errores.append(
                "Las observaciones no pueden superar "
                "los 200 caracteres."
            )

        mascota = None

        if datos["mascota"].isdigit():
            mascota = mascotas.filter(
                id=int(datos["mascota"])
            ).first()

        fecha_hora, errores_fecha = validar_cita(
            servicio,
            mascota,
            fecha_texto,
        )

        errores.extend(errores_fecha)

        if not errores:

            cita = Cita.objects.create(
                cliente=request.user,
                mascota=mascota,
                servicio=servicio,
                fecha_hora=fecha_hora,
                observaciones=datos["observaciones"],

                # Guardar el precio acordado en esta cita.
                precio_servicio=servicio.precio,
            )

            # Incorporar la cita automáticamente al carrito.
            agregada = carrito_pedidos.agregar_cita(
                request,
                cita.id,
            )

            if agregada:
                messages.success(
                    request,
                    "Su cita fue solicitada correctamente. "
                    "El servicio se agregó a su carrito para "
                    "que pueda incluirlo en su pedido.",
                )
            else:
                messages.warning(
                    request,
                    "La cita fue creada, pero no fue posible "
                    "agregar el servicio al carrito. "
                    "Consulte sus citas.",
                )

            return redirect("mis_citas")

    contexto = {
        "servicio": servicio,
        "mascotas": mascotas,
        "datos": datos,
        "errores": errores,
    }

    return render(
        request,
        "app_agenda/agendar.html",
        contexto,
    )


# ============================================================
# CONSULTAR MIS CITAS
# ============================================================

@never_cache
@login_required
def mis_citas(request):

    citas = (
        Cita.objects.filter(cliente=request.user)
        .select_related("servicio", "mascota")
        .order_by("fecha_hora")
    )

    contexto = {
        "citas": citas,
    }

    return render(
        request,
        "app_agenda/mis_citas.html",
        contexto,
    )


# ============================================================
# CANCELAR UNA CITA
# ============================================================

@never_cache
@login_required
@require_POST
def cancelar_cita(request, id):

    cita = get_object_or_404(
        Cita,
        id=id,
        cliente=request.user,
    )

    if hasattr(cita, "detalle_pedido"):
        messages.error(
            request,
            "Esta cita ya forma parte de un pedido y no "
            "puede cancelarse desde esta sección.",
        )

        return redirect("mis_citas")

    if cita.estado in ("SOLICITADA", "CONFIRMADA"):

        cita.estado = "CANCELADA"

        cita.save(
            update_fields=["estado"]
        )

        # Retirar la cita del carrito de esta sesión.
        carrito_pedidos.quitar_cita(
            request,
            cita.id,
        )

        messages.success(
            request,
            "La cita fue cancelada correctamente.",
        )

    else:

        messages.error(
            request,
            "Esta cita ya no se puede cancelar.",
        )

    return redirect("mis_citas")
