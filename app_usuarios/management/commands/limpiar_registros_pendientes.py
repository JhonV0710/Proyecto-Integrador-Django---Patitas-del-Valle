from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from app_usuarios.models import (
    IntentoRegistro,
    SolicitudVerificacionCorreo,
)


Usuario = get_user_model()


class Command(BaseCommand):
    help = (
        "Elimina cuentas pendientes de verificación vencidas "
        "y registros antiguos de intentos de registro."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dias",
            type=int,
            default=3,
            help=(
                "Días que se permiten para verificar una cuenta. "
                "Valor predeterminado: 3."
            ),
        )

    def handle(self, *args, **options):
        dias = options["dias"]

        if dias < 1:
            self.stdout.write(
                self.style.ERROR(
                    "El número de días debe ser mayor que cero."
                )
            )
            return

        ahora = timezone.now()

        fecha_limite_cuentas = (
            ahora - timedelta(days=dias)
        )

        fecha_limite_intentos = (
            ahora - timedelta(days=1)
        )

        with transaction.atomic():

            # Si una cuenta fue activada directamente por un
            # administrador, ya no necesita una solicitud pendiente.
            solicitudes_activas = (
                SolicitudVerificacionCorreo.objects.filter(
                    usuario__is_active=True,
                )
            )

            solicitudes_activas_eliminadas = (
                solicitudes_activas.count()
            )

            solicitudes_activas.delete()

            # Seleccionar exclusivamente usuarios:
            # - Inactivos.
            # - Con una solicitud de verificación.
            # - Con solicitud vencida.
            # - No protegidos por administración.
            # - Que no sean administradores ni superusuarios.
            usuarios_vencidos = (
                SolicitudVerificacionCorreo.objects.filter(
                    usuario__is_active=False,
                    usuario__is_staff=False,
                    usuario__is_superuser=False,
                    creado_en__lt=fecha_limite_cuentas,
                    excluir_de_limpieza=False,
                )
                .values_list(
                    "usuario_id",
                    flat=True,
                )
            )

            ids_usuarios_vencidos = list(
                usuarios_vencidos
            )

            cantidad_usuarios_eliminados = len(
                ids_usuarios_vencidos
            )

            if ids_usuarios_vencidos:
                Usuario.objects.filter(
                    pk__in=ids_usuarios_vencidos,
                ).delete()

            # El límite de registro utiliza una ventana de una hora.
            # Por eso conservamos los intentos durante 24 horas
            # y después eliminamos los registros antiguos.
            intentos_antiguos = IntentoRegistro.objects.filter(
                creado_en__lt=fecha_limite_intentos,
            )

            cantidad_intentos_eliminados = (
                intentos_antiguos.count()
            )

            intentos_antiguos.delete()

        self.stdout.write(
            self.style.SUCCESS(
                "Limpieza finalizada correctamente."
            )
        )

        self.stdout.write(
            f"Cuentas pendientes eliminadas: "
            f"{cantidad_usuarios_eliminados}"
        )

        self.stdout.write(
            f"Solicitudes de cuentas ya activas eliminadas: "
            f"{solicitudes_activas_eliminadas}"
        )

        self.stdout.write(
            f"Intentos antiguos eliminados: "
            f"{cantidad_intentos_eliminados}"
        )
