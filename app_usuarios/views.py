import binascii
import ipaddress
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
)
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import (
    url_has_allowed_host_and_scheme,
    urlsafe_base64_decode,
    urlsafe_base64_encode,
)
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import (
    IntentoRegistro,
    Mascota,
    Perfil,
    SolicitudVerificacionCorreo,
)
from .permisos import crear_roles


logger = logging.getLogger(__name__)

Usuario = get_user_model()

CAMPOS_REGISTRO = (
    "username",
    "first_name",
    "last_name",
    "email",
    "telefono",
    "direccion",
    "barrio",
)

# Máximo de envíos permitidos desde una IP.
MAXIMO_REGISTROS_POR_HORA = 5

# Ventana de tiempo utilizada para controlar los intentos.
VENTANA_REGISTRO = timedelta(hours=1)


def obtener_ip_cliente(request):
    """
    Obtiene la IP del visitante.

    En local se utiliza REMOTE_ADDR.
    En Render se prioriza CF-Connecting-IP.
    Si no está disponible, se utiliza el primer valor
    de X-Forwarded-For según la información de Render.

    Los valores se validan antes de almacenarlos.
    """

    if settings.DEBUG:
        ip_recibida = request.META.get("REMOTE_ADDR", "")
    else:
        ip_recibida = request.META.get(
            "HTTP_CF_CONNECTING_IP",
            "",
        )

        if not ip_recibida:
            forwarded_for = request.META.get(
                "HTTP_X_FORWARDED_FOR",
                "",
            )

            if forwarded_for:
                ip_recibida = forwarded_for.split(",")[0].strip()

        if not ip_recibida:
            ip_recibida = request.META.get("REMOTE_ADDR", "")

    try:
        return str(ipaddress.ip_address(ip_recibida.strip()))
    except (ValueError, AttributeError):
        # Último recurso para no omitir el control por falta de IP.
        return "0.0.0.0"


def registrar_intento_permitido(ip_address):
    """
    Registra un intento y determina si todavía está permitido.

    Los cinco primeros intentos dentro de una hora se permiten.
    El siguiente se rechaza.
    """

    ahora = timezone.now()
    limite = ahora - VENTANA_REGISTRO

    cantidad = IntentoRegistro.objects.filter(
        ip_address=ip_address,
        creado_en__gte=limite,
    ).count()

    if cantidad >= MAXIMO_REGISTROS_POR_HORA:
        return False

    IntentoRegistro.objects.create(
        ip_address=ip_address,
    )

    return True


def validar_registro(datos, password, password2, correo_confirmacion):
    """Valida los datos del formulario de registro."""

    errores = []

    # Nombre de usuario
    username = datos["username"]

    if not username:
        errores.append("El nombre de usuario es obligatorio.")
    elif len(username) > 150:
        errores.append(
            "El nombre de usuario no puede superar los 150 caracteres."
        )
    elif Usuario.objects.filter(username__iexact=username).exists():
        errores.append("Ese nombre de usuario ya está en uso.")

    # Nombre y apellido
    if not datos["first_name"]:
        errores.append("El nombre es obligatorio.")
    elif len(datos["first_name"]) < 2:
        errores.append("El nombre debe tener al menos 2 caracteres.")

    if len(datos["last_name"]) > 150:
        errores.append(
            "El apellido no puede superar los 150 caracteres."
        )

    # Correo electrónico
    correo = datos["email"]

    if not correo:
        errores.append("El correo electrónico es obligatorio.")
    else:
        try:
            validate_email(correo)
        except ValidationError:
            errores.append("El correo electrónico no es válido.")

        if Usuario.objects.filter(email__iexact=correo).exists():
            errores.append(
                "Ya existe una cuenta con ese correo electrónico."
            )

    # Confirmación del correo electrónico
    if not correo_confirmacion:
        errores.append("Debe confirmar el correo electrónico.")
    elif correo and correo.casefold() != correo_confirmacion.casefold():
        errores.append("Los correos electrónicos no coinciden.")

    # Teléfono
    telefono = datos["telefono"]

    if telefono and not telefono.isdigit():
        errores.append("El teléfono debe contener solamente números.")

    # Contraseñas
    if password != password2:
        errores.append("Las contraseñas no coinciden.")
    else:
        usuario_temporal = Usuario(
            username=username,
            first_name=datos["first_name"],
            last_name=datos["last_name"],
            email=correo,
        )

        try:
            validate_password(password, user=usuario_temporal)
        except ValidationError as error:
            errores.extend(error.messages)

    return errores


def enviar_correo_verificacion(request, usuario):
    """Genera el enlace y envía el correo de verificación."""

    uid = urlsafe_base64_encode(
        force_bytes(usuario.pk)
    )

    token = default_token_generator.make_token(usuario)

    ruta_verificacion = reverse(
        "verificar_correo",
        kwargs={
            "uidb64": uid,
            "token": token,
        },
    )

    enlace = request.build_absolute_uri(ruta_verificacion)

    asunto = "Verifica tu cuenta de Patitas del Valle"

    mensaje = (
        f"Hola {usuario.first_name or usuario.username}:\n\n"
        "Gracias por registrarte en Patitas del Valle.\n\n"
        "Para verificar tu dirección de correo electrónico "
        "y activar tu cuenta, abre el siguiente enlace:\n\n"
        f"{enlace}\n\n"
        "Por seguridad, este enlace tiene una vigencia limitada.\n\n"
        "Si no solicitaste esta cuenta, puedes ignorar este mensaje.\n\n"
        "Saludos,\n"
        "Equipo de Patitas del Valle"
    )

    resultado = send_mail(
        subject=asunto,
        message=mensaje,
        from_email=None,
        recipient_list=[usuario.email],
        fail_silently=False,
    )

    if resultado != 1:
        raise RuntimeError(
            "El servidor de correo no confirmó el envío."
        )


@never_cache
def registro(request):
    """Registra un cliente pendiente de verificar su correo."""

    if request.user.is_authenticated:
        return redirect("inicio")

    errores = []
    datos = {}

    if request.method == "POST":

        datos = {
            campo: request.POST.get(campo, "").strip()
            for campo in CAMPOS_REGISTRO
        }

        datos["email_confirmacion"] = request.POST.get(
            "email_confirmacion",
            "",
        ).strip()

        # Controlar el límite antes de procesar el formulario.
        ip_address = obtener_ip_cliente(request)

        if not registrar_intento_permitido(ip_address):

            errores.append(
                "Has alcanzado el límite de cinco intentos de registro "
                "por hora desde tu conexión. Inténtalo nuevamente "
                "cuando haya transcurrido una hora desde tus primeros "
                "intentos."
            )

        else:

            password = request.POST.get("password", "")
            password2 = request.POST.get("password2", "")

            errores = validar_registro(
                datos,
                password,
                password2,
                datos["email_confirmacion"],
            )

            if not errores:
                try:
                    # La cuenta, su perfil y su solicitud de
                    # verificación se crean en una misma transacción.
                    with transaction.atomic():

                        usuario = Usuario.objects.create_user(
                            username=datos["username"],
                            email=datos["email"],
                            password=password,
                            first_name=datos["first_name"],
                            last_name=datos["last_name"],
                            is_active=False,
                        )

                        Perfil.objects.create(
                            usuario=usuario,
                            telefono=datos["telefono"],
                            direccion=datos["direccion"],
                            barrio=datos["barrio"],
                        )

                        cliente, _ = crear_roles()
                        usuario.groups.add(cliente)

                        SolicitudVerificacionCorreo.objects.create(
                            usuario=usuario,
                        )

                        # El envío se realiza antes de confirmar la
                        # transacción. Si falla, se revierte el registro.
                        enviar_correo_verificacion(
                            request,
                            usuario,
                        )

                except IntegrityError:
                    errores.append(
                        "No fue posible crear la cuenta porque alguno "
                        "de los datos ya existe. Revise el formulario."
                    )

                except Exception:
                    logger.exception(
                        "Error al registrar una cuenta o enviar "
                        "su correo de verificación."
                    )

                    errores.append(
                        "No fue posible completar el registro ni enviar "
                        "el correo de verificación. Inténtelo nuevamente "
                        "más tarde."
                    )

                else:
                    messages.success(
                        request,
                        "Tu registro fue recibido. Hemos enviado un enlace "
                        "de verificación a tu correo electrónico. "
                        "Abre ese enlace para activar tu cuenta antes "
                        "de iniciar sesión.",
                    )

                    return redirect("login")

    return render(
        request,
        "app_usuarios/registro.html",
        {
            "errores": errores,
            "datos": datos,
        },
    )


@never_cache
def verificar_correo(request, uidb64, token):
    """Verifica el enlace recibido y activa la cuenta."""

    try:
        uid = force_str(
            urlsafe_base64_decode(uidb64)
        )

        usuario = Usuario.objects.get(pk=uid)

    except (
        TypeError,
        ValueError,
        OverflowError,
        UnicodeDecodeError,
        binascii.Error,
        Usuario.DoesNotExist,
    ):
        usuario = None

    if usuario is None:
        messages.error(
            request,
            "El enlace de verificación no es válido o ha caducado.",
        )
        return redirect("login")

    if usuario.is_active:
        # Si un administrador ya activó la cuenta, retirar
        # cualquier solicitud de verificación que haya quedado.
        SolicitudVerificacionCorreo.objects.filter(
            usuario=usuario,
        ).delete()

        messages.info(
            request,
            "Esta cuenta ya había sido verificada. "
            "Puedes iniciar sesión normalmente.",
        )

        return redirect("login")

    if not default_token_generator.check_token(usuario, token):
        messages.error(
            request,
            "El enlace de verificación no es válido o ha caducado.",
        )

        return redirect("login")

    with transaction.atomic():

        usuario.is_active = True

        usuario.save(
            update_fields=["is_active"]
        )

        SolicitudVerificacionCorreo.objects.filter(
            usuario=usuario,
        ).delete()

    messages.success(
        request,
        "¡Tu correo electrónico fue verificado correctamente! "
        "Tu cuenta ya está activa. Ahora puedes iniciar sesión.",
    )

    return redirect("login")


@never_cache
def iniciar_sesion(request):
    """Autentica al usuario e inicia su sesión."""

    if request.user.is_authenticated:
        return redirect("inicio")

    siguiente = (
        request.POST.get("next")
        or request.GET.get("next", "")
    )

    error = None

    if request.method == "POST":

        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        usuario = authenticate(
            request,
            username=username,
            password=password,
        )

        if usuario is not None:

            login(request, usuario)

            messages.success(
                request,
                f"Hola de nuevo, "
                f"{usuario.first_name or usuario.username}.",
            )

            destino_seguro = (
                bool(siguiente)
                and url_has_allowed_host_and_scheme(
                    siguiente,
                    allowed_hosts={request.get_host()},
                    require_https=request.is_secure(),
                )
            )

            if destino_seguro:
                return redirect(siguiente)

            return redirect("inicio")

        usuario_pendiente = Usuario.objects.filter(
            username__iexact=username
        ).first()

        if (
            usuario_pendiente is not None
            and not usuario_pendiente.is_active
            and usuario_pendiente.check_password(password)
            and SolicitudVerificacionCorreo.objects.filter(
                usuario=usuario_pendiente,
            ).exists()
        ):
            error = (
                "Tu cuenta aún no está verificada. Revisa tu correo "
                "electrónico y abre el enlace de verificación para "
                "poder iniciar sesión."
            )

        else:
            error = "Usuario o contraseña incorrectos."

    return render(
        request,
        "app_usuarios/login.html",
        {
            "error": error,
            "siguiente": siguiente,
        },
    )


@never_cache
@login_required
def perfil(request):
    """
    Muestra la información del usuario autenticado
    y únicamente sus propias mascotas.
    """

    perfil_cliente, _ = Perfil.objects.get_or_create(
        usuario=request.user
    )

    mascotas = Mascota.objects.filter(
        propietario=request.user
    )

    return render(
        request,
        "app_usuarios/perfil.html",
        {
            "perfil": perfil_cliente,
            "mascotas": mascotas,
        },
    )


@never_cache
@login_required
def nueva_mascota(request):
    """Permite al usuario autenticado registrar una mascota."""

    errores = []

    datos = {
        "nombre": "",
        "especie": Mascota.ESPECIES[0][0],
        "raza": "",
        "edad_anios": "1",
    }

    if request.method == "POST":

        datos = {
            campo: request.POST.get(campo, "").strip()
            for campo in (
                "nombre",
                "especie",
                "raza",
                "edad_anios",
            )
        }

        especies_validas = [
            codigo for codigo, nombre in Mascota.ESPECIES
        ]

        if not datos["nombre"]:
            errores.append(
                "El nombre de la mascota es obligatorio."
            )
        elif len(datos["nombre"]) > 60:
            errores.append(
                "El nombre no puede superar los 60 caracteres."
            )

        if datos["especie"] not in especies_validas:
            errores.append(
                "Seleccione una especie válida."
            )

        if len(datos["raza"]) > 60:
            errores.append(
                "La raza no puede superar los 60 caracteres."
            )

        edad = None

        if not datos["edad_anios"].isdigit():
            errores.append(
                "La edad debe ser un número entero entre 0 y 40."
            )
        else:
            edad = int(datos["edad_anios"])

            if edad > 40:
                errores.append(
                    "La edad debe estar entre 0 y 40 años."
                )

        if not errores:

            Mascota.objects.create(
                propietario=request.user,
                nombre=datos["nombre"],
                especie=datos["especie"],
                raza=datos["raza"],
                edad_anios=edad,
            )

            messages.success(
                request,
                f"{datos['nombre']} fue registrado(a) correctamente.",
            )

            return redirect("perfil")

    return render(
        request,
        "app_usuarios/mascota_form.html",
        {
            "errores": errores,
            "datos": datos,
            "especies": Mascota.ESPECIES,
        },
    )


@require_POST
def cerrar_sesion(request):
    """Cierra la sesión mediante una petición POST."""

    logout(request)

    messages.info(
        request,
        "Su sesión se cerró correctamente.",
    )

    return redirect("inicio")
