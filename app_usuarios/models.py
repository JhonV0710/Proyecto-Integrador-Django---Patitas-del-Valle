from django.conf import settings
from django.db import models


class Perfil(models.Model):
    """Almacena información adicional del cliente."""

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
    )

    telefono = models.CharField(
        max_length=15,
        blank=True,
        verbose_name="Teléfono",
    )

    direccion = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="Dirección",
    )

    barrio = models.CharField(
        max_length=80,
        blank=True,
        verbose_name="Barrio",
    )

    def __str__(self):
        return f"Perfil de {self.usuario.username}"


class Mascota(models.Model):
    """Registra las mascotas pertenecientes a cada cliente."""

    ESPECIES = [
        ("PERRO", "Perro"),
        ("GATO", "Gato"),
        ("OTRA", "Otra"),
    ]

    propietario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mascotas",
    )

    nombre = models.CharField(max_length=60)

    especie = models.CharField(
        max_length=5,
        choices=ESPECIES,
        default="PERRO",
    )

    raza = models.CharField(
        max_length=60,
        blank=True,
    )

    edad_anios = models.PositiveSmallIntegerField(
        default=1,
        verbose_name="Edad (años)",
    )

    def __str__(self):
        return f"{self.nombre} ({self.get_especie_display()})"


class SolicitudVerificacionCorreo(models.Model):
    """
    Identifica una cuenta pendiente de verificar su correo.

    Las solicitudes vencidas pueden utilizarse para limpiar
    cuentas que nunca completaron el registro.
    """

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="solicitud_verificacion",
        verbose_name="Usuario",
    )

    creado_en = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de registro",
        db_index=True,
    )

    excluir_de_limpieza = models.BooleanField(
        default=False,
        verbose_name="Proteger de limpieza automática",
        help_text=(
            "Activa esta opción para conservar esta cuenta pendiente "
            "aunque supere los tres días de espera."
        ),
    )

    class Meta:
        verbose_name = "Solicitud de verificación"
        verbose_name_plural = "Solicitudes de verificación"
        ordering = ("-creado_en",)

    def __str__(self):
        return f"Verificación pendiente: {self.usuario.username}"


class SolicitudCambioCorreo(models.Model):
    """
    Guarda temporalmente la nueva dirección de correo de un usuario.

    El correo que ya está verificado no se reemplaza hasta que
    el usuario abra el enlace de confirmación enviado a la dirección nueva.
    """

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="solicitud_cambio_correo",
        verbose_name="Usuario",
    )

    correo_nuevo = models.EmailField(
        max_length=254,
        verbose_name="Nuevo correo electrónico",
    )

    creado_en = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de solicitud",
    )

    class Meta:
        verbose_name = "Solicitud de cambio de correo"
        verbose_name_plural = "Solicitudes de cambio de correo"
        ordering = ("-creado_en",)

    def __str__(self):
        return (
            f"Cambio de correo pendiente: {self.usuario.username} "
            f"-> {self.correo_nuevo}"
        )


class IntentoRegistro(models.Model):
    """
    Registra los intentos de envío del formulario de registro.

    Los registros antiguos se eliminan periódicamente.
    """

    ip_address = models.GenericIPAddressField(
        verbose_name="Dirección IP",
    )

    creado_en = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha del intento",
    )

    class Meta:
        verbose_name = "Intento de registro"
        verbose_name_plural = "Intentos de registro"
        ordering = ("-creado_en",)

        indexes = [
            models.Index(
                fields=["ip_address", "creado_en"],
                name="appusr_ip_fecha_idx",
            ),
        ]

    def __str__(self):
        return f"{self.ip_address} - {self.creado_en}"