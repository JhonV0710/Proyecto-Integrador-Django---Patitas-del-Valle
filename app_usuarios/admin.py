from django.contrib import admin

from .models import Mascota, Perfil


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