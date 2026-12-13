
from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
)
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import Mascota, Perfil
from .permisos import crear_roles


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
        errores.append("El apellido no puede superar los 150 caracteres.")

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


@never_cache
def registro(request):
    """Registra un cliente y crea su perfil."""

    if request.user.is_authenticated:
        return redirect("inicio")

    errores = []
    datos = {}

    if request.method == "POST":
        datos = {
            campo: request.POST.get(campo, "").strip()
            for campo in CAMPOS_REGISTRO
        }

        # Este dato solo se usa para validar el formulario.
        # No se guarda como un campo adicional del usuario.
        datos["email_confirmacion"] = request.POST.get(
            "email_confirmacion", ""
        ).strip()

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
                # El usuario y su perfil deben crearse juntos.
                with transaction.atomic():
                    usuario = Usuario.objects.create_user(
                        username=datos["username"],
                        email=datos["email"],
                        password=password,
                        first_name=datos["first_name"],
                        last_name=datos["last_name"],
                    )

                    Perfil.objects.create(
                        usuario=usuario,
                        telefono=datos["telefono"],
                        direccion=datos["direccion"],
                        barrio=datos["barrio"],
                    )

                    cliente, _ = crear_roles()
                    usuario.groups.add(cliente)

            except IntegrityError:
                errores.append(
                    "No fue posible crear la cuenta porque alguno de "
                    "los datos ya existe. Revise el formulario."
                )

            else:
                login(request, usuario)

                messages.success(
                    request,
                    f"¡Bienvenido(a), {usuario.first_name} "
                    f"{usuario.last_name}! Su cuenta fue creada correctamente.",
                )

                return redirect("inicio")

    return render(
        request,
        "app_usuarios/registro.html",
        {
            "errores": errores,
            "datos": datos,
        },
    )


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
                f"Hola de nuevo, {usuario.first_name or usuario.username}.",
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

        # Validar nombre
        if not datos["nombre"]:
            errores.append(
                "El nombre de la mascota es obligatorio."
            )
        elif len(datos["nombre"]) > 60:
            errores.append(
                "El nombre no puede superar los 60 caracteres."
            )

        # Validar especie
        if datos["especie"] not in especies_validas:
            errores.append(
                "Seleccione una especie válida."
            )

        # Validar raza
        if len(datos["raza"]) > 60:
            errores.append(
                "La raza no puede superar los 60 caracteres."
            )

        # Validar edad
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

        # Registrar mascota si no existen errores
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

    messages.info(request, "Su sesión se cerró correctamente.")

    return redirect("inicio")
