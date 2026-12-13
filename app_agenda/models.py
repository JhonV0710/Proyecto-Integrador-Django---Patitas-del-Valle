from decimal import Decimal

from django.core.validators import MinValueValidator
from django.conf import settings
from django.db import models
from django.db.models import Q

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota


class Cita(models.Model):
    """Registra las citas solicitadas para las mascotas."""

    ESTADOS = [
        ("SOLICITADA", "Solicitada"),
        ("CONFIRMADA", "Confirmada"),
        ("REALIZADA", "Realizada"),
        ("CANCELADA", "Cancelada"),
    ]

    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="citas",
    )

    mascota = models.ForeignKey(
        Mascota,
        on_delete=models.CASCADE,
    )

    servicio = models.ForeignKey(
        Servicio,
        on_delete=models.PROTECT,
    )

    # Copia del precio del servicio al crear la cita.
    # Permite conservar el precio acordado aunque cambie el catálogo.
    precio_servicio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[
            MinValueValidator(
                Decimal("0.00"),
                message="El precio de la cita no puede ser negativo.",
            )
        ],
        editable=False,
        verbose_name="Precio acordado",
    )

    fecha_hora = models.DateTimeField(
        verbose_name="Fecha y hora",
    )

    estado = models.CharField(
        max_length=10,
        choices=ESTADOS,
        default="SOLICITADA",
    )

    observaciones = models.CharField(
        max_length=200,
        blank=True,
    )

    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_hora"]

        constraints = [
            models.CheckConstraint(
                condition=Q(precio_servicio__gte=Decimal("0.00")),
                name="cita_precio_no_negativo",
            ),
        ]

    def save(self, *args, **kwargs):
        """
        Captura el precio actual del servicio al crear la cita
        cuando no se ha proporcionado un precio explícito.
        """

        if (
            self._state.adding
            and self.servicio_id
            and self.precio_servicio == Decimal("0.00")
        ):
            self.precio_servicio = self.servicio.precio

        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.servicio.nombre} - "
            f"{self.mascota.nombre} - "
            f"{self.fecha_hora:%d/%m/%Y %H:%M}"
        )
