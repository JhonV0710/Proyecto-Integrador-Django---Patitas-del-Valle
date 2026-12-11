from django.contrib import admin

from .models import DetallePedido, Pedido


class DetallePedidoInline(admin.TabularInline):
    """Muestra los productos de cada pedido dentro de su detalle."""

    model = DetallePedido
    extra = 0

    # Protege el historial de compra frente a modificaciones accidentales.
    readonly_fields = (
        "producto",
        "nombre_producto",
        "precio_unitario",
        "cantidad",
    )

    can_delete = False
    max_num = 0
    show_change_link = False


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "cliente",
        "creado_en",
        "metodo_pago",
        "total",
        "estado",
    )

    list_filter = (
        "estado",
        "metodo_pago",
        "creado_en",
    )

    search_fields = (
        "id",
        "cliente__username",
        "cliente__email",
        "direccion_entrega",
    )

    list_editable = ("estado",)

    readonly_fields = (
        "total",
        "creado_en",
    )

    inlines = (DetallePedidoInline,)

    list_select_related = ("cliente",)

    ordering = ("-creado_en",)
