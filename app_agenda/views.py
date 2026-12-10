from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota

from .models import Cita


# ============================================================
# REGLAS DEL HORARIO DE ATENCIÓN
# ============================================================

HORA_APERTURA = 8
HORA_CIERRE = 17
DIA_CERRADO = 6  # Lunes = 0 ... Domingo = 6

ANTICIPACION_MINIMA = 1
INTERVALOS_PERMITIDOS = (0, 30)


# ============================================================
# VALIDACIÓN DE CITAS
# ============================================================

def validar_cita(servicio, mascota, fecha_texto):
    """
    Valida los datos necesarios para solicitar una cita.

    Devuelve:
        (fecha_hora, errores)

    Si hay errores, fecha_hora será None.
    """

    errores = []

    # 1. Comprobar que se haya seleccionado una mascota.
    if mascota is None:
        errores.append("Seleccione una de sus mascotas.")

    # 2. Convertir el texto del formulario a datetime.
    try:
        fecha_naive = datetime.strptime(
            fecha_texto,
            "%Y-%m-%dT%H:%M",
        )

    except (TypeError, ValueError):
        errores.append("Indique una fecha y hora válidas.")
        return None, errores

    # 3. Asignar la zona horaria configurada en Django.
    fecha_hora = timezone.make_aware(
        fecha_naive,
        timezone.get_current_timezone(),
    )

    # 4. Validar anticipación mínima.
    anticipacion = timedelta(hours=ANTICIPACION_MINIMA)

    if fecha_hora < timezone.now() + anticipacion:
        errores.append(
            "La cita debe programarse con al menos "
            "una hora de anticipación."
        )

    # 5. No permitir citas los domingos.
    if fecha_hora.weekday() == DIA_CERRADO:
        errores.append(
            "No atendemos los domingos. "
            "Elija un día de lunes a sábado."
        )

    # 6. Validar horario.
    if not (HORA_APERTURA <= fecha_hora.hour < HORA_CIERRE):
        errores.append(
            "El horario de atención es de 8:00 a. m. "
            "a 5:00 p. m."
        )

    # 7. Validar intervalos de 30 minutos.
    if fecha_hora.minute not in INTERVALOS_PERMITIDOS:
        errores.append(
            "Las citas se programan en punto o y media "
            "(por ejemplo, 9:00 o 9:30)."
        )

    # 8. Comprobar que el servicio no tenga otra cita
    # activa en la misma fecha y hora.
    if servicio is not None:

        cupo_ocupado = (
            Cita.objects
            .filter(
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

    # Solo se consultan las mascotas pertenecientes al cliente.
    mascotas = Mascota.objects.filter(
        propietario=request.user
    )

    # Evitar que alguien solicite una cita sin haber registrado
    # previamente una mascota.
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
            "observaciones": request.POST.get("observaciones", "").strip(),
        }

        fecha_texto = (
            f"{datos['fecha']}T{datos['hora']}"
            if datos["fecha"] and datos["hora"]
            else ""
        )

        # Validar longitud de las observaciones.
        if len(datos["observaciones"]) > 200:
            errores.append(
                "Las observaciones no pueden superar "
                "los 200 caracteres."
            )

        # Buscar la mascota dentro de las mascotas del usuario.
        # Así impedimos que se envíe el ID de una mascota ajena.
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

            Cita.objects.create(
                cliente=request.user,
                mascota=mascota,
                servicio=servicio,
                fecha_hora=fecha_hora,
                observaciones=datos["observaciones"],
            )

            messages.success(
                request,
                "Su cita fue solicitada. "
                "Le confirmaremos pronto.",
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
        Cita.objects
        .filter(cliente=request.user)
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

    # La cita debe pertenecer al usuario que inició sesión.
    cita = get_object_or_404(
        Cita,
        id=id,
        cliente=request.user,
    )

    # Solo se pueden cancelar citas solicitadas o confirmadas.
    if cita.estado in ("SOLICITADA", "CONFIRMADA"):

        cita.estado = "CANCELADA"

        cita.save(
            update_fields=["estado"]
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