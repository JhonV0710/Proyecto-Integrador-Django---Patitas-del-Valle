from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Mascota


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def editar_mascota(request, mascota_id):
    """
    Permite editar una mascota únicamente a su propietario.

    La búsqueda siempre utiliza el usuario de la sesión.
    No se recibe el propietario desde el formulario.
    """

    mascota = get_object_or_404(
        Mascota,
        pk=mascota_id,
        propietario=request.user,
    )

    errores = []

    datos = {
        "nombre": mascota.nombre,
        "especie": mascota.especie,
        "raza": mascota.raza,
        "edad_anios": str(mascota.edad_anios),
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

        # ---------------------------------------------------------
        # Validar nombre
        # ---------------------------------------------------------

        if not datos["nombre"]:
            errores.append(
                "El nombre de la mascota es obligatorio."
            )
        elif len(datos["nombre"]) > 60:
            errores.append(
                "El nombre no puede superar los 60 caracteres."
            )

        # ---------------------------------------------------------
        # Validar especie
        # ---------------------------------------------------------

        especies_validas = {
            codigo
            for codigo, nombre in Mascota.ESPECIES
        }

        if datos["especie"] not in especies_validas:
            errores.append(
                "Seleccione una especie válida."
            )

        # ---------------------------------------------------------
        # Validar raza
        # ---------------------------------------------------------

        if len(datos["raza"]) > 60:
            errores.append(
                "La raza no puede superar los 60 caracteres."
            )

        # ---------------------------------------------------------
        # Validar edad
        # ---------------------------------------------------------

        edad = None
        edad_texto = datos["edad_anios"]

        if (
            not edad_texto.isascii()
            or not edad_texto.isdigit()
            or len(edad_texto) > 2
        ):
            errores.append(
                "La edad debe ser un número entero entre 0 y 40."
            )
        else:
            edad = int(edad_texto)

            if edad > 40:
                errores.append(
                    "La edad debe estar entre 0 y 40 años."
                )

        # ---------------------------------------------------------
        # Guardar cambios
        # ---------------------------------------------------------

        if not errores:

            with transaction.atomic():

                # Se vuelve a comprobar la propiedad dentro de
                # la transacción antes de modificar el registro.
                mascota_actual = get_object_or_404(
                    Mascota.objects.select_for_update(),
                    pk=mascota_id,
                    propietario=request.user,
                )

                mascota_actual.nombre = datos["nombre"]
                mascota_actual.especie = datos["especie"]
                mascota_actual.raza = datos["raza"]
                mascota_actual.edad_anios = edad

                mascota_actual.save(
                    update_fields=[
                        "nombre",
                        "especie",
                        "raza",
                        "edad_anios",
                    ]
                )

            messages.success(
                request,
                f"Los datos de {datos['nombre']} "
                "fueron actualizados correctamente.",
            )

            return redirect("perfil")

    return render(
        request,
        "app_usuarios/mascota_form.html",
        {
            "errores": errores,
            "datos": datos,
            "especies": Mascota.ESPECIES,
            "modo_edicion": True,
        },
    )