from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Categoria(models.Model):
    """Clasifica los productos de la tienda."""

    nombre = models.CharField(
        max_length=60,
        unique=True,
        verbose_name="Nombre de la categoría",
    )

    descripcion = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="Descripción",
    )

    class Meta:
        verbose_name = "categoría"
        verbose_name_plural = "categorías"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    """Representa los productos disponibles en la tienda."""

    nombre = models.CharField(max_length=120)

    descripcion = models.TextField(
        blank=True,
        verbose_name="Descripción",
    )

    precio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(
                Decimal("0.00"),
                message="El precio no puede ser negativo.",
            )
        ],
    )

    stock = models.PositiveIntegerField(
        default=0,
        verbose_name="Unidades en inventario",
    )

    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        verbose_name="Categoría",
    )

    imagen = models.ImageField(
        upload_to="productos/",
        blank=True,
    )

    disponible = models.BooleanField(default=True)

    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nombre"]

        constraints = [
            models.CheckConstraint(
                condition=Q(precio__gte=Decimal("0.00")),
                name="producto_precio_no_negativo",
            ),
        ]

    def __str__(self):
        return self.nombre


class Servicio(models.Model):
    """Representa los servicios ofrecidos para las mascotas."""

    TIPOS = [
        ("PELUQUERIA", "Peluquería"),
        ("VETERINARIA", "Veterinaria"),
        ("PASEO", "Paseo"),
    ]

    nombre = models.CharField(max_length=120)

    tipo = models.CharField(
        max_length=12,
        choices=TIPOS,
    )

    descripcion = models.TextField(
        blank=True,
        verbose_name="Descripción",
    )

    precio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(
                Decimal("0.00"),
                message="El precio no puede ser negativo.",
            )
        ],
    )

    duracion_minutos = models.PositiveIntegerField(
        default=60,
        verbose_name="Duración (minutos)",
    )

    imagen = models.ImageField(
        upload_to="servicios/",
        blank=True,
    )

    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["tipo", "nombre"]

        constraints = [
            models.CheckConstraint(
                condition=Q(precio__gte=Decimal("0.00")),
                name="servicio_precio_no_negativo",
            ),
        ]

    def __str__(self):
        return f"{self.nombre} ({self.get_tipo_display()})"
