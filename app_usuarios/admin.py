from django.contrib import admin

from .models import (
    IntentoRegistro,
    Mascota,
    Perfil,
    SolicitudVerificacionCorreo,
)


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = (
        "usuario",
        "telefono",
        "barrio",
    )

    search_fields = (
        "usuario__username",
        "usuario__email",
        "telefono",
        "barrio",
    )

    list_select_related = ("usuario",)


@admin.register(Mascota)
class MascotaAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "especie",
        "raza",
        "edad_anios",
        "propietario",
    )

    list_filter = ("especie",)

    search_fields = (
        "nombre",
        "raza",
        "propietario__username",
        "propietario__email",
    )

    list_select_related = ("propietario",)

    ordering = ("nombre",)


@admin.register(SolicitudVerificacionCorreo)
class SolicitudVerificacionCorreoAdmin(admin.ModelAdmin):
    list_display = (
        "usuario",
        "correo_usuario",
        "creado_en",
        "excluir_de_limpieza",
    )

    list_filter = (
        "excluir_de_limpieza",
        "creado_en",
    )

    search_fields = (
        "usuario__username",
        "usuario__email",
    )

    list_select_related = ("usuario",)

    readonly_fields = (
        "usuario",
        "creado_en",
    )

    ordering = ("-creado_en",)

    @admin.display(description="Correo electrónico")
    def correo_usuario(self, obj):
        return obj.usuario.email
