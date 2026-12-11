from django.contrib import admin
from django.utils.html import format_html

from .models import Categoria, Producto, Servicio


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "descripcion")
    search_fields = ("nombre",)
    ordering = ("nombre",)


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "categoria",
        "precio",
        "stock",
        "alerta_stock",
        "disponible",
    )

    list_filter = ("categoria", "disponible")

    search_fields = ("nombre", "categoria__nombre")

    list_editable = ("precio", "stock", "disponible")

    # Los productos con menos unidades aparecen primero.
    ordering = ("stock", "nombre")

    @admin.display(
        description="Estado del inventario",
        ordering="stock",
    )
    def alerta_stock(self, obj):
        """Muestra una alerta según las unidades disponibles."""

        if obj.stock == 0:
            return format_html(
                '<span style="color: #b02a37; font-weight: bold;">{}</span>',
                "Agotado",
            )

        if obj.stock < 5:
            return format_html(
                '<span style="color: #b45309; font-weight: bold;">{} ({})</span>',
                "Bajo stock",
                obj.stock,
            )

        return "Suficiente"


@admin.register(Servicio)
class ServicioAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "tipo",
        "precio",
        "duracion_minutos",
        "activo",
    )

    list_filter = ("tipo", "activo")

    search_fields = ("nombre", "descripcion")

    list_editable = ("precio", "activo")

    ordering = ("tipo", "nombre")
