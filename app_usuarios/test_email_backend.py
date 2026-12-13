import json
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMessage
from django.test import SimpleTestCase, override_settings

from .email_backend import (
    BrevoAPIError,
    BrevoEmailBackend,
)


class RespuestaSimulada:
    """Simula una respuesta exitosa de la API."""

    def __init__(self, codigo=201):
        self.codigo = codigo

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def getcode(self):
        return self.codigo


@override_settings(
    BREVO_API_KEY="clave-api-de-prueba",
    BREVO_SENDER_EMAIL="remitente@correo.example",
    BREVO_SENDER_NAME="Patitas del Valle",
)
class BrevoEmailBackendTests(SimpleTestCase):
    """Comprueba el envío de correos mediante Brevo."""

    def setUp(self):
        self.backend = BrevoEmailBackend()

        self.mensaje = EmailMessage(
            subject="Prueba de Patitas del Valle",
            body="Mensaje de prueba.",
            from_email=None,
            to=["destinatario@correo.example"],
        )

    @patch(
        "app_usuarios.email_backend.urlopen",
        return_value=RespuestaSimulada(),
    )
    def test_envia_correo_correctamente(self, mock_urlopen):
        cantidad = self.backend.send_messages(
            [self.mensaje]
        )

        self.assertEqual(cantidad, 1)

        solicitud = mock_urlopen.call_args.args[0]

        self.assertEqual(
            solicitud.full_url,
            "https://api.brevo.com/v3/smtp/email",
        )

        self.assertEqual(
            solicitud.get_method(),
            "POST",
        )

        self.assertEqual(
            solicitud.get_header("Api-key"),
            "clave-api-de-prueba",
        )

        datos = json.loads(
            solicitud.data.decode("utf-8")
        )

        self.assertEqual(
            datos["sender"]["email"],
            "remitente@correo.example",
        )

        self.assertEqual(
            datos["sender"]["name"],
            "Patitas del Valle",
        )

        self.assertEqual(
            datos["to"][0]["email"],
            "destinatario@correo.example",
        )

        self.assertEqual(
            datos["subject"],
            "Prueba de Patitas del Valle",
        )

        self.assertEqual(
            datos["textContent"],
            "Mensaje de prueba.",
        )

    @patch(
        "app_usuarios.email_backend.urlopen",
        return_value=RespuestaSimulada(),
    )
    def test_admite_copia_y_copia_oculta(self, mock_urlopen):
        self.mensaje.cc = ["copia@correo.example"]
        self.mensaje.bcc = ["oculta@correo.example"]

        cantidad = self.backend.send_messages(
            [self.mensaje]
        )

        self.assertEqual(cantidad, 1)

        solicitud = mock_urlopen.call_args.args[0]

        datos = json.loads(
            solicitud.data.decode("utf-8")
        )

        self.assertEqual(
            datos["cc"][0]["email"],
            "copia@correo.example",
        )

        self.assertEqual(
            datos["bcc"][0]["email"],
            "oculta@correo.example",
        )

    def test_requiere_clave_api(self):
        with override_settings(
            BREVO_API_KEY="",
        ):
            backend = BrevoEmailBackend()

            with self.assertRaises(ImproperlyConfigured):
                backend.send_messages(
                    [self.mensaje]
                )

    def test_requiere_remitente_verificado(self):
        with override_settings(
            BREVO_SENDER_EMAIL="",
        ):
            backend = BrevoEmailBackend()

            with self.assertRaises(ImproperlyConfigured):
                backend.send_messages(
                    [self.mensaje]
                )

    @patch(
        "app_usuarios.email_backend.urlopen",
    )
    def test_procesa_error_devuelto_por_brevo(self, mock_urlopen):
        error_http = HTTPError(
            url="https://api.brevo.com/v3/smtp/email",
            code=401,
            msg="Unauthorized",
            hdrs=None,
            fp=BytesIO(
                b'{"message":"Invalid API key"}'
            ),
        )

        mock_urlopen.side_effect = error_http

        with self.assertRaises(BrevoAPIError):
            self.backend.send_messages(
                [self.mensaje]
            )

    @patch(
        "app_usuarios.email_backend.urlopen",
        return_value=RespuestaSimulada(),
    )
    def test_lista_vacia_no_realiza_solicitudes(self, mock_urlopen):
        cantidad = self.backend.send_messages([])

        self.assertEqual(cantidad, 0)

        mock_urlopen.assert_not_called()
