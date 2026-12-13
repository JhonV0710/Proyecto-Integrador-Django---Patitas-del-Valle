import re
from urllib.parse import urlparse
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from app_usuarios.models import Perfil, SolicitudCambioCorreo


Usuario = get_user_model()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class EdicionPerfilTests(TestCase):
    """Comprueba la edición del perfil y la verificación del correo nuevo."""

    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="cliente_prueba",
            email="cliente@correo.example",
            password="ClaveSegura#2026",
            first_name="Carlos",
            last_name="Pérez",
        )

        self.perfil = Perfil.objects.create(
            usuario=self.usuario,
            telefono="3001234567",
            direccion="Calle 10",
            barrio="Centro",
        )

        self.otro_usuario = Usuario.objects.create_user(
            username="otro_cliente",
            email="otro@correo.example",
            password="ClaveSegura#2026",
            first_name="Laura",
            last_name="Gómez",
        )

        self.client.force_login(self.usuario)

    def datos_formulario(self, **cambios):
        """Devuelve un formulario válido con los campos modificables."""

        datos = {
            "first_name": "Carlos",
            "last_name": "Pérez",
            "email": "cliente@correo.example",
            "telefono": "3001234567",
            "direccion": "Calle 10",
            "barrio": "Centro",
        }

        datos.update(cambios)
        return datos

    def obtener_token(self, mensaje_correo):
        """Extrae el token del enlace incluido en un correo de prueba."""

        enlaces = re.findall(
            r"https?://[^\s]+",
            mensaje_correo.body,
        )

        self.assertTrue(
            enlaces,
            "El correo no contiene un enlace de confirmación.",
        )

        enlace = enlaces[-1].rstrip(".,)")
        ruta = urlparse(enlace).path

        return ruta.rstrip("/").rsplit("/", 1)[-1]

    def test_edicion_protegida_requiere_inicio_de_sesion(self):
        self.client.logout()

        respuesta = self.client.get(
            reverse("editar_perfil"),
        )

        self.assertEqual(respuesta.status_code, 302)

    def test_edita_datos_personales_sin_cambiar_el_correo(self):
        respuesta = self.client.post(
            reverse("editar_perfil"),
            self.datos_formulario(
                first_name="Carlos Andrés",
                last_name="Pérez López",
                telefono="3119876543",
                direccion="Carrera 20",
                barrio="San Fernando",
                # Un ID enviado manualmente no debe elegir otra cuenta.
                usuario_id=str(self.otro_usuario.pk),
            ),
        )

        self.assertRedirects(
            respuesta,
            reverse("perfil"),
        )

        self.usuario.refresh_from_db()
        self.perfil.refresh_from_db()
        self.otro_usuario.refresh_from_db()

        self.assertEqual(
            self.usuario.first_name,
            "Carlos Andrés",
        )
        self.assertEqual(
            self.usuario.last_name,
            "Pérez López",
        )
        self.assertEqual(
            self.usuario.email,
            "cliente@correo.example",
        )

        self.assertEqual(
            self.perfil.telefono,
            "3119876543",
        )
        self.assertEqual(
            self.perfil.direccion,
            "Carrera 20",
        )
        self.assertEqual(
            self.perfil.barrio,
            "San Fernando",
        )

        # La cuenta de otro cliente no se ha modificado.
        self.assertEqual(
            self.otro_usuario.first_name,
            "Laura",
        )
        self.assertEqual(
            self.otro_usuario.email,
            "otro@correo.example",
        )

        # Editar otros datos no debe mandar un correo innecesario.
        self.assertEqual(len(mail.outbox), 0)

    def test_rechaza_un_correo_que_ya_pertenece_a_otro_usuario(self):
        respuesta = self.client.post(
            reverse("editar_perfil"),
            self.datos_formulario(
                first_name="Nombre que no debe guardarse",
                email="otro@correo.example",
            ),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Ya existe otra cuenta con ese correo electrónico.",
        )

        self.usuario.refresh_from_db()

        self.assertEqual(
            self.usuario.first_name,
            "Carlos",
        )
        self.assertEqual(
            self.usuario.email,
            "cliente@correo.example",
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_rechaza_un_telefono_con_letras(self):
        respuesta = self.client.post(
            reverse("editar_perfil"),
            self.datos_formulario(
                telefono="300ABC",
            ),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "El teléfono debe contener solamente números.",
        )

        self.perfil.refresh_from_db()

        self.assertEqual(
            self.perfil.telefono,
            "3001234567",
        )

    def test_cambio_de_correo_queda_pendiente_hasta_confirmarlo(self):
        respuesta = self.client.post(
            reverse("editar_perfil"),
            self.datos_formulario(
                email="nuevo@correo.example",
            ),
        )

        self.assertRedirects(
            respuesta,
            reverse("perfil"),
        )

        self.usuario.refresh_from_db()

        solicitud = SolicitudCambioCorreo.objects.get(
            usuario=self.usuario,
        )

        # El correo original sigue siendo el correo registrado.
        self.assertEqual(
            self.usuario.email,
            "cliente@correo.example",
        )

        # La cuenta permanece activa.
        self.assertTrue(self.usuario.is_active)

        self.assertEqual(
            solicitud.correo_nuevo,
            "nuevo@correo.example",
        )

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            mail.outbox[0].to,
            ["nuevo@correo.example"],
        )

        self.assertIn(
            "confirmar-correo/",
            mail.outbox[0].body,
        )

    def test_enlace_valido_confirma_el_correo_nuevo(self):
        self.client.post(
            reverse("editar_perfil"),
            self.datos_formulario(
                email="nuevo@correo.example",
            ),
        )

        token = self.obtener_token(mail.outbox[0])

        respuesta = self.client.get(
            reverse(
                "confirmar_cambio_correo",
                kwargs={"token": token},
            ),
        )

        self.assertRedirects(
            respuesta,
            reverse("perfil"),
        )

        self.usuario.refresh_from_db()

        self.assertEqual(
            self.usuario.email,
            "nuevo@correo.example",
        )

        self.assertFalse(
            SolicitudCambioCorreo.objects.filter(
                usuario=self.usuario,
            ).exists()
        )

    def test_enlace_antiguo_no_confirma_otra_direccion(self):
        self.client.post(
            reverse("editar_perfil"),
            self.datos_formulario(
                email="primero@correo.example",
            ),
        )

        token_antiguo = self.obtener_token(mail.outbox[0])

        self.client.post(
            reverse("editar_perfil"),
            self.datos_formulario(
                email="segundo@correo.example",
            ),
        )

        respuesta = self.client.get(
            reverse(
                "confirmar_cambio_correo",
                kwargs={"token": token_antiguo},
            ),
        )

        self.assertEqual(respuesta.status_code, 302)

        self.usuario.refresh_from_db()

        solicitud = SolicitudCambioCorreo.objects.get(
            usuario=self.usuario,
        )

        self.assertEqual(
            self.usuario.email,
            "cliente@correo.example",
        )
        self.assertEqual(
            solicitud.correo_nuevo,
            "segundo@correo.example",
        )

    @patch(
        "app_usuarios.perfil_views.send_mail",
        side_effect=OSError("Fallo de envío simulado"),
    )
    def test_fallo_de_correo_revierte_todos_los_cambios(self, envio_simulado):
        respuesta = self.client.post(
            reverse("editar_perfil"),
            self.datos_formulario(
                first_name="Nombre nuevo",
                telefono="3111111111",
                email="nuevo@correo.example",
            ),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "No fue posible guardar los cambios.",
        )

        self.usuario.refresh_from_db()
        self.perfil.refresh_from_db()

        # El proceso es atómico: no se guardan cambios parciales.
        self.assertEqual(
            self.usuario.first_name,
            "Carlos",
        )
        self.assertEqual(
            self.usuario.email,
            "cliente@correo.example",
        )
        self.assertEqual(
            self.perfil.telefono,
            "3001234567",
        )

        self.assertFalse(
            SolicitudCambioCorreo.objects.filter(
                usuario=self.usuario,
            ).exists()
        )

        envio_simulado.assert_called_once()