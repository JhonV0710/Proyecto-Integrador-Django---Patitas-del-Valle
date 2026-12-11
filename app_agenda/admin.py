from django.contrib import admin

from .models import Cita


@admin.register(Cita)
class CitaAdmin(admin.ModelAdmin):
    list_display = (
        "servicio",
        "mascota",
        "cliente",
        "fecha_hora",
        "estado",
    )

    list_filter = (
        "estado",
        "servicio__tipo",
        "fecha_hora",
    )

    search_fields = (
        "mascota__nombre",
        "cliente__username",
        "cliente__email",
        "servicio__nombre",
    )

    list_editable = ("estado",)

    list_select_related = (
        "servicio",
        "mascota",
        "cliente",
    )

    ordering = ("fecha_hora",)