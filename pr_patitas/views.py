from django.shortcuts import render
from django.views.decorators.cache import never_cache

from app_catalogo.models import Producto, Servicio


@never_cache
def inicio(request):
    """
    Muestra la portada con productos y servicios
    consultados desde la base de datos.
    """

    destacados = (
        Producto.objects
        .filter(disponible=True, stock__gt=0)
        .select_related("categoria")
        .order_by("-creado_en")[:4]
    )

    servicios = (
        Servicio.objects
        .filter(activo=True)
        .order_by("tipo", "nombre")[:3]
    )

    contexto = {
        "destacados": destacados,
        "servicios": servicios,
    }

    return render(request, "inicio.html", contexto)