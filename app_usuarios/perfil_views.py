import logging

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache

from .models import Perfil, SolicitudCambioCorreo


logger = logging.getLogger(__name__)

Usuario = get_user_model()

SAL_CAMBIO_CORREO = "app_usuarios.confirmar_cambio_correo"

# El enlace de cambio de correo vence después de 24 horas.
VIGENCIA_ENLACE_CAMBIO_CORREO = 60 * 60 * 24


def enviar_correo_cambio(request, usuario, correo_nuevo):
    """
    Envía el enlace para confirmar una nueva dirección de correo.

    La dirección actual del usuario permanece sin cambios hasta
    que el enlace sea utilizado correctamente.
    """

    token = signing.dumps(
        {
            "usuario_id": str(usuario.pk),
            "correo_nuevo": correo_nuevo,
        },
        salt=SAL_CAMBIO_CORREO,
    )

    ruta = reverse(
        "confirmar_cambio_correo",
        kwargs={"token": token},
    )

    enlace = request.build_absolute_uri(ruta)

    asunto = "Confirma tu nuevo correo electrónico - Patitas del Valle"

    nombre = usuario.first_name or usuario.username

    mensaje = (
        f"Hola {nombre}:\n\n"
        "Has solicitado cambiar el correo electrónico de tu cuenta "
        "de Patitas del Valle.\n\n"
        "Para confirmar la nueva dirección, abre el siguiente enlace:\n\n"
        f"{enlace}\n\n"
        "El enlace vence después de 24 horas. "
        "Hasta que confirmes el cambio, tu correo electrónico actual "
        "seguirá registrado en tu cuenta.\n\n"
        "Si no solicitaste este cambio, ignora este mensaje. "
        "Tu correo actual no será reemplazado sin la confirmación.\n\n"
        "Saludos,\n"
        "Equipo de Patitas del Valle"
    )

    resultado = send_mail(
        subject=asunto,
        message=mensaje,
        from_email=None,
        recipient_list=[correo_nuevo],
        fail_silently=False,
    )

    if resultado != 1:
        raise RuntimeError(
            "El servidor de correo no confirmó el envío del mensaje."
        )


@never_cache
@login_required
def editar_perfil(request):
    """
    Permite al usuario autenticado modificar exclusivamente
    sus propios datos personales y los datos de su perfil.
    """

    usuario_inicial = Usuario.objects.get(pk=request.user.pk)

    perfil_inicial, _ = Perfil.objects.get_or_create(
        usuario=usuario_inicial,
    )

    solicitud_inicial = SolicitudCambioCorreo.objects.filter(
        usuario=usuario_inicial,
    ).first()

    # Si ya existe un cambio pendiente, mostramos esa dirección
    # para que el usuario pueda volver a solicitar su confirmación.
    correo_mostrado = (
        solicitud_inicial.correo_nuevo
        if solicitud_inicial
        else usuario_inicial.email
    )

    datos = {
        "first_name": usuario_inicial.first_name,
        "last_name": usuario_inicial.last_name,
        "email": correo_mostrado,
        "telefono": perfil_inicial.telefono,
        "direccion": perfil_inicial.direccion,
        "barrio": perfil_inicial.barrio,
    }

    errores = []

    if request.method == "POST":

        datos = {
            campo: request.POST.get(campo, "").strip()
            for campo in (
                "first_name",
                "last_name",
                "email",
                "telefono",
                "direccion",
                "barrio",
            )
        }

        # ---------------------------------------------------------
        # Validar nombre
        # ---------------------------------------------------------

        nombre = datos["first_name"]

        if not nombre:
            errores.append("El nombre es obligatorio.")
        elif len(nombre) < 2:
            errores.append(
                "El nombre debe tener al menos 2 caracteres."
            )
        elif len(nombre) > 150:
            errores.append(
                "El nombre no puede superar los 150 caracteres."
            )

        # ---------------------------------------------------------
        # Validar apellido
        # ---------------------------------------------------------

        if len(datos["last_name"]) > 150:
            errores.append(
                "El apellido no puede superar los 150 caracteres."
            )

        # ---------------------------------------------------------
        # Validar correo electrónico
        # ---------------------------------------------------------

        correo_nuevo = datos["email"]
        correo_valido = True

        if not correo_nuevo:
            errores.append(
                "El correo electrónico es obligatorio."
            )
            correo_valido = False

        elif len(correo_nuevo) > 254:
            errores.append(
                "El correo electrónico no puede superar "
                "los 254 caracteres."
            )
            correo_valido = False

        else:
            try:
                validate_email(correo_nuevo)
            except ValidationError:
                errores.append(
                    "El correo electrónico no tiene un formato válido."
                )
                correo_valido = False

        if correo_valido:
            correo_en_uso = Usuario.objects.filter(
                email__iexact=correo_nuevo,
            ).exclude(
                pk=request.user.pk,
            ).exists()

            if correo_en_uso:
                errores.append(
                    "Ya existe otra cuenta con ese correo electrónico."
                )

        # ---------------------------------------------------------
        # Validar teléfono
        # ---------------------------------------------------------

        telefono = datos["telefono"]

        if len(telefono) > 15:
            errores.append(
                "El teléfono no puede superar los 15 caracteres."
            )
        elif telefono and not telefono.isdigit():
            errores.append(
                "El teléfono debe contener solamente números."
            )

        # ---------------------------------------------------------
        # Validar dirección
        # ---------------------------------------------------------

        if len(datos["direccion"]) > 200:
            errores.append(
                "La dirección no puede superar los 200 caracteres."
            )

        # ---------------------------------------------------------
        # Validar barrio
        # ---------------------------------------------------------

        if len(datos["barrio"]) > 80:
            errores.append(
                "El barrio no puede superar los 80 caracteres."
            )

        correo_cambio_enviado = False
        correo_cambio_cancelado = False

        if not errores:

            try:
                with transaction.atomic():

                    # Volvemos a consultar el usuario de la sesión.
                    # Nunca recibimos del formulario un ID de usuario
                    # que permita elegir qué cuenta se va a modificar.
                    usuario_guardado = Usuario.objects.select_for_update().get(
                        pk=request.user.pk,
                    )

                    # Comprobar otra vez el correo para reducir
                    # el riesgo de conflictos concurrentes.
                    correo_en_uso = Usuario.objects.filter(
                        email__iexact=correo_nuevo,
                    ).exclude(
                        pk=usuario_guardado.pk,
                    ).exists()

                    if correo_en_uso:
                        errores.append(
                            "Ya existe otra cuenta con ese "
                            "correo electrónico. No se guardaron "
                            "los cambios."
                        )

                    else:
                        perfil_guardado, _ = Perfil.objects.get_or_create(
                            usuario=usuario_guardado,
                        )

                        solicitud_pendiente = (
                            SolicitudCambioCorreo.objects.filter(
                                usuario=usuario_guardado,
                            ).first()
                        )

                        correo_actual = usuario_guardado.email

                        # Actualizar nombre y apellido.
                        usuario_guardado.first_name = datos["first_name"]
                        usuario_guardado.last_name = datos["last_name"]

                        usuario_guardado.save(
                            update_fields=[
                                "first_name",
                                "last_name",
                            ],
                        )

                        # Actualizar teléfono, dirección y barrio.
                        perfil_guardado.telefono = datos["telefono"]
                        perfil_guardado.direccion = datos["direccion"]
                        perfil_guardado.barrio = datos["barrio"]

                        perfil_guardado.save(
                            update_fields=[
                                "telefono",
                                "direccion",
                                "barrio",
                            ],
                        )

                        # Si el correo solicitado es diferente del
                        # verificado, guardar la solicitud pendiente
                        # y enviar un enlace a la nueva dirección.
                        if (
                            correo_nuevo.casefold()
                            != correo_actual.casefold()
                        ):

                            SolicitudCambioCorreo.objects.update_or_create(
                                usuario=usuario_guardado,
                                defaults={
                                    "correo_nuevo": correo_nuevo,
                                },
                            )

                            enviar_correo_cambio(
                                request,
                                usuario_guardado,
                                correo_nuevo,
                            )

                            correo_cambio_enviado = True

                        elif solicitud_pendiente is not None:

                            # Volver a seleccionar el correo actual
                            # cancela un cambio todavía pendiente.
                            solicitud_pendiente.delete()
                            correo_cambio_cancelado = True

            except IntegrityError:
                logger.exception(
                    "Conflicto de base de datos al editar un perfil."
                )

                errores.append(
                    "No fue posible guardar los datos debido a un "
                    "conflicto con la información existente. "
                    "Revisa los datos e inténtalo nuevamente."
                )

            except Exception:
                logger.exception(
                    "Error al editar los datos personales del usuario."
                )

                errores.append(
                    "No fue posible guardar los cambios. Si solicitaste "
                    "un cambio de correo, verifica que el servicio de "
                    "correo esté disponible e inténtalo de nuevo."
                )

            if not errores:

                if correo_cambio_enviado:
                    messages.success(
                        request,
                        "Tus datos personales fueron actualizados. "
                        f"Enviamos un enlace a {correo_nuevo}. "
                        "El correo se cambiará cuando confirmes ese "
                        "enlace; mientras tanto, tu dirección actual "
                        "seguirá registrada.",
                    )

                elif correo_cambio_cancelado:
                    messages.success(
                        request,
                        "Tus datos personales fueron actualizados. "
                        "Se canceló el cambio de correo pendiente "
                        "y se conservó tu dirección actual.",
                    )

                else:
                    messages.success(
                        request,
                        "Tus datos personales fueron actualizados "
                        "correctamente.",
                    )

                return redirect("perfil")

    # Volver a consultar los datos que deben mostrarse en la página.
    usuario_actual = Usuario.objects.get(pk=request.user.pk)

    solicitud_actual = SolicitudCambioCorreo.objects.filter(
        usuario=usuario_actual,
    ).first()

    return render(
        request,
        "app_usuarios/editar_perfil.html",
        {
            "errores": errores,
            "datos": datos,
            "correo_actual": usuario_actual.email,
            "solicitud_cambio_correo": solicitud_actual,
        },
    )


@never_cache
def confirmar_cambio_correo(request, token):
    """
    Confirma el nuevo correo mediante un enlace firmado y temporal.

    El token contiene la cuenta y la dirección solicitada. Si se
    solicitó después otro cambio, el enlace anterior deja de servir.
    """

    try:
        contenido = signing.loads(
            token,
            salt=SAL_CAMBIO_CORREO,
            max_age=VIGENCIA_ENLACE_CAMBIO_CORREO,
        )

        if (
            not isinstance(contenido, dict)
            or not contenido.get("usuario_id")
            or not contenido.get("correo_nuevo")
        ):
            raise signing.BadSignature(
                "El enlace no contiene los datos esperados."
            )

        usuario_id = contenido["usuario_id"]
        correo_del_token = contenido["correo_nuevo"]

    except (
        signing.BadSignature,
        signing.SignatureExpired,
        TypeError,
        ValueError,
        KeyError,
    ):
        messages.error(
            request,
            "El enlace para cambiar el correo no es válido, "
            "ya venció o fue reemplazado por una solicitud más reciente.",
        )
        return redirect("login")

    resultado = None

    try:
        with transaction.atomic():

            usuario = Usuario.objects.select_for_update().get(
                pk=usuario_id,
            )

            solicitud = (
                SolicitudCambioCorreo.objects.select_for_update().get(
                    usuario=usuario,
                )
            )

            # Un enlace de una solicitud anterior no puede verificar
            # una dirección diferente de la que está pendiente ahora.
            if (
                solicitud.correo_nuevo.casefold()
                != correo_del_token.casefold()
            ):
                resultado = "enlace_anterior"

            else:
                # Volver a revisar la unicidad porque otra cuenta
                # podría haber registrado esa dirección entretanto.
                correo_en_uso = Usuario.objects.filter(
                    email__iexact=solicitud.correo_nuevo,
                ).exclude(
                    pk=usuario.pk,
                ).exists()

                if correo_en_uso:
                    resultado = "correo_en_uso"

                else:
                    usuario.email = solicitud.correo_nuevo

                    usuario.save(
                        update_fields=["email"],
                    )

                    solicitud.delete()
                    resultado = "confirmado"

    except (
        Usuario.DoesNotExist,
        SolicitudCambioCorreo.DoesNotExist,
        TypeError,
        ValueError,
    ):
        messages.error(
            request,
            "El enlace ya no corresponde a una solicitud pendiente "
            "o la solicitud fue eliminada.",
        )
        return redirect("login")

    if resultado == "enlace_anterior":
        messages.error(
            request,
            "Este enlace pertenece a una solicitud anterior. "
            "Utiliza el enlace del último correo que recibiste.",
        )

    elif resultado == "correo_en_uso":
        messages.error(
            request,
            "No se pudo cambiar el correo porque esa dirección ya "
            "está registrada por otra cuenta. Entra a tu perfil "
            "y solicita el cambio con otra dirección.",
        )

    else:
        messages.success(
            request,
            "Tu nuevo correo electrónico fue confirmado y actualizado "
            "correctamente.",
        )

    # Si el usuario abrió su enlace mientras seguía conectado,
    # regresará a su perfil. De lo contrario, irá al inicio de sesión.
    if (
        request.user.is_authenticated
        and str(request.user.pk) == str(usuario_id)
    ):
        return redirect("perfil")

    return redirect("login")