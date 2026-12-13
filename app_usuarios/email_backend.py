import json
from email.utils import parseaddr
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.mail.backends.base import BaseEmailBackend


class BrevoAPIError(Exception):
    """Representa un error al enviar un correo mediante Brevo."""


class BrevoEmailBackend(BaseEmailBackend):
    """
    Motor de correo personalizado para Django.

    Envía correos transaccionales mediante la API HTTPS de Brevo.
    No utiliza conexiones SMTP.
    """

    API_URL = "https://api.brevo.com/v3/smtp/email"

    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(
            fail_silently=fail_silently,
            **kwargs,
        )

        self.timeout = 20

    @staticmethod
    def obtener_destinatarios(direcciones):
        """Convierte las direcciones de Django al formato de Brevo."""

        destinatarios = []

        for direccion in direcciones or []:
            nombre, correo = parseaddr(direccion)

            if not correo:
                raise BrevoAPIError(
                    f"Dirección de correo no válida: {direccion}"
                )

            destinatario = {
                "email": correo,
            }

            if nombre:
                destinatario["name"] = nombre

            destinatarios.append(destinatario)

        return destinatarios

    def enviar_mensaje(self, mensaje):
        """Construye y envía un mensaje individual."""

        api_key = getattr(
            settings,
            "BREVO_API_KEY",
            "",
        )

        correo_remitente = getattr(
            settings,
            "BREVO_SENDER_EMAIL",
            "",
        )

        nombre_remitente = getattr(
            settings,
            "BREVO_SENDER_NAME",
            "Patitas del Valle",
        )

        if not api_key:
            raise ImproperlyConfigured(
                "Falta configurar BREVO_API_KEY."
            )

        if not correo_remitente:
            raise ImproperlyConfigured(
                "Falta configurar BREVO_SENDER_EMAIL."
            )

        if mensaje.attachments:
            raise BrevoAPIError(
                "Este motor todavía no admite archivos adjuntos."
            )

        destinatarios = self.obtener_destinatarios(
            mensaje.to
        )

        if not destinatarios:
            raise BrevoAPIError(
                "El mensaje no tiene destinatarios."
            )

        datos = {
            "sender": {
                "name": nombre_remitente,
                "email": correo_remitente,
            },
            "to": destinatarios,
            "subject": mensaje.subject,
        }

        # Copias normales.
        copias = self.obtener_destinatarios(
            mensaje.cc
        )

        if copias:
            datos["cc"] = copias

        # Copias ocultas.
        copias_ocultas = self.obtener_destinatarios(
            mensaje.bcc
        )

        if copias_ocultas:
            datos["bcc"] = copias_ocultas

        # Dirección para responder.
        respuestas = self.obtener_destinatarios(
            mensaje.reply_to
        )

        if respuestas:
            datos["replyTo"] = respuestas[0]

        # Contenido del mensaje.
        alternativas = getattr(
            mensaje,
            "alternatives",
            [],
        ) or []

        contenido_html = next(
            (
                contenido
                for contenido, tipo in alternativas
                if tipo == "text/html"
            ),
            None,
        )

        if contenido_html:
            datos["htmlContent"] = contenido_html

        elif mensaje.content_subtype == "html":
            datos["htmlContent"] = mensaje.body

        else:
            datos["textContent"] = mensaje.body

        cuerpo = json.dumps(
            datos,
            ensure_ascii=False,
        ).encode("utf-8")

        solicitud = Request(
            self.API_URL,
            data=cuerpo,
            headers={
                "accept": "application/json",
                "api-key": api_key,
                "content-type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(
                solicitud,
                timeout=self.timeout,
            ) as respuesta:

                codigo = respuesta.getcode()

                if not 200 <= codigo < 300:
                    raise BrevoAPIError(
                        f"Brevo respondió con el código HTTP {codigo}."
                    )

        except HTTPError as error:
            detalle = error.read().decode(
                "utf-8",
                errors="replace",
            )

            raise BrevoAPIError(
                f"Brevo rechazó el envío. "
                f"Código HTTP: {error.code}. "
                f"Detalle: {detalle}"
            ) from error

        except URLError as error:
            raise BrevoAPIError(
                f"No fue posible conectar con Brevo: {error.reason}"
            ) from error

        return True

    def send_messages(self, email_messages):
        """Envía una colección de mensajes mediante la API."""

        if not email_messages:
            return 0

        cantidad_enviada = 0

        for mensaje in email_messages:

            try:
                self.enviar_mensaje(mensaje)

            except Exception:
                if self.fail_silently:
                    continue

                raise

            cantidad_enviada += 1

        return cantidad_enviada
