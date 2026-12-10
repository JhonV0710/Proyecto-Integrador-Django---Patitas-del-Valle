from django.shortcuts import render
from django.views.decorators.cache import never_cache

from app_catalogo.models import Producto, Servicio


@never_cache
def inicio(request):
    """
    Muestra la portada con productos y servicios
    consultados directamente desde la base de datos.
    """

    contexto = {
        "destacados": (
            Producto.objects
            .filter(disponible=True, stock__gt=0)
            .select_related("categoria")[:4]
        ),

        "servicios": (
            Servicio.objects
            .filter(activo=True)[:3]
        ),
    }

    return render(request, "inicio.html", contexto)