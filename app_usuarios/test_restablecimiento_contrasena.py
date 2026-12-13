import re
from urllib.parse import urlparse

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse


Usuario = get_user_model()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class RestablecimientoContrasenaTests(TestCase):
    """Comprueba el proceso de restablecimiento de contraseña."""

    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="cliente_prueba",
            email="cliente@correo.example",
            password="ClaveAnterior#2026",
            first_name="Carlos",
            last_name="Pérez",
            is_active=True,
        )

    def obtener_enlace_recuperacion(self):
        """
        Obtiene el enlace de recuperación incluido en el correo
        de prueba y devuelve su ruta local.
        """

        self.assertEqual(
            len(mail.outbox),
            1,
            "Se esperaba recibir un correo de recuperación.",
        )

        enlaces = re.findall(
            r"https?://[^\s]+",
            mail.outbox[0].body,
        )

        self.assertTrue(
            enlaces,
            "El correo no contiene ningún enlace.",
        )

        enlace = enlaces[0].rstrip(".,)")
        return urlparse(enlace).path

    def test_pagina_de_solicitud_de_recuperacion(self):
        respuesta = self.client.get(
            reverse("password_reset"),
        )

        self.assertEqual(respuesta.status_code, 200)

        self.assertContains(
            respuesta,
            "Recuperar contraseña",
        )

    def test_correo_existente_recibe_enlace(self):
        respuesta = self.client.post(
            reverse("password_reset"),
            {
                "email": self.usuario.email,
            },
        )

        self.assertRedirects(
            respuesta,
            reverse("password_reset_done"),
        )

        self.assertEqual(len(mail.outbox), 1)

        self.assertEqual(
            mail.outbox[0].to,
            [self.usuario.email],
        )

        self.assertIn(
            "restablecer/",
            mail.outbox[0].body,
        )

    def test_correo_inexistente_no_revela_si_hay_cuenta(self):
        respuesta = self.client.post(
            reverse("password_reset"),
            {
                "email": "inexistente@correo.example",
            },
        )

        self.assertRedirects(
            respuesta,
            reverse("password_reset_done"),
        )

        self.assertEqual(len(mail.outbox), 0)

        # La respuesta pública es la misma que para una dirección
        # existente. No se revela si hay una cuenta asociada.
        self.assertContains(
            self.client.get(reverse("password_reset_done")),
            "Si existe una cuenta activa",
        )

    def test_cuenta_inactiva_no_recibe_enlace(self):
        self.usuario.is_active = False
        self.usuario.save(update_fields=["is_active"])

        respuesta = self.client.post(
            reverse("password_reset"),
            {
                "email": self.usuario.email,
            },
        )

        self.assertRedirects(
            respuesta,
            reverse("password_reset_done"),
        )

        self.assertEqual(len(mail.outbox), 0)

    def test_enlace_valido_permite_cambiar_contrasena(self):
        self.client.post(
            reverse("password_reset"),
            {
                "email": self.usuario.email,
            },
        )

        ruta_enlace = self.obtener_enlace_recuperacion()

        # Django puede redirigir a una URL protegida por sesión
        # después de comprobar el token inicial.
        respuesta = self.client.get(
            ruta_enlace,
            follow=True,
        )

        self.assertEqual(respuesta.status_code, 200)

        self.assertContains(
            respuesta,
            "Crear nueva contraseña",
        )

        ruta_formulario = respuesta.request["PATH_INFO"]

        respuesta_guardado = self.client.post(
            ruta_formulario,
            {
                "new_password1": "NuevaClaveSegura#2026",
                "new_password2": "NuevaClaveSegura#2026",
            },
            follow=True,
        )

        self.assertEqual(
            respuesta_guardado.status_code,
            200,
        )

        self.assertContains(
            respuesta_guardado,
            "Contraseña actualizada",
        )

        self.usuario.refresh_from_db()

        self.assertTrue(
            self.usuario.check_password(
                "NuevaClaveSegura#2026",
            )
        )

        self.assertFalse(
            self.usuario.check_password(
                "ClaveAnterior#2026",
            )
        )

    def test_contrasenas_diferentes_son_rechazadas(self):
        self.client.post(
            reverse("password_reset"),
            {
                "email": self.usuario.email,
            },
        )

        ruta_enlace = self.obtener_enlace_recuperacion()

        respuesta = self.client.get(
            ruta_enlace,
            follow=True,
        )

        ruta_formulario = respuesta.request["PATH_INFO"]

        respuesta_guardado = self.client.post(
            ruta_formulario,
            {
                "new_password1": "NuevaClaveSegura#2026",
                "new_password2": "OtraClaveSegura#2026",
            },
        )

        self.assertEqual(
            respuesta_guardado.status_code,
            200,
        )

        self.usuario.refresh_from_db()

        self.assertTrue(
            self.usuario.check_password(
                "ClaveAnterior#2026",
            )
        )

    def test_contrasena_debil_es_rechazada(self):
        self.client.post(
            reverse("password_reset"),
            {
                "email": self.usuario.email,
            },
        )

        ruta_enlace = self.obtener_enlace_recuperacion()

        respuesta = self.client.get(
            ruta_enlace,
            follow=True,
        )

        ruta_formulario = respuesta.request["PATH_INFO"]

        respuesta_guardado = self.client.post(
            ruta_formulario,
            {
                "new_password1": "12345678",
                "new_password2": "12345678",
            },
        )

        self.assertEqual(
            respuesta_guardado.status_code,
            200,
        )

        self.usuario.refresh_from_db()

        self.assertTrue(
            self.usuario.check_password(
                "ClaveAnterior#2026",
            )
        )

    def test_enlace_invalido_no_permite_cambiar_contrasena(self):
        from django.utils.http import urlsafe_base64_encode
        from django.utils.encoding import force_bytes

        uid = urlsafe_base64_encode(
            force_bytes(self.usuario.pk),
        )

        ruta_invalida = reverse(
            "password_reset_confirm",
            kwargs={
                "uidb64": uid,
                "token": "token-invalido",
            },
        )

        respuesta = self.client.get(
            ruta_invalida,
            follow=True,
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "El enlace de recuperación no es válido",
        )

        self.usuario.refresh_from_db()

        self.assertTrue(
            self.usuario.check_password(
                "ClaveAnterior#2026",
            )
        )

    def test_nueva_contrasena_permite_iniciar_sesion(self):
        self.client.post(
            reverse("password_reset"),
            {
                "email": self.usuario.email,
            },
        )

        ruta_enlace = self.obtener_enlace_recuperacion()

        respuesta = self.client.get(
            ruta_enlace,
            follow=True,
        )

        ruta_formulario = respuesta.request["PATH_INFO"]

        self.client.post(
            ruta_formulario,
            {
                "new_password1": "NuevaClaveSegura#2026",
                "new_password2": "NuevaClaveSegura#2026",
            },
        )

        respuesta_login = self.client.post(
            reverse("login"),
            {
                "username": self.usuario.username,
                "password": "NuevaClaveSegura#2026",
            },
        )

        self.assertRedirects(
            respuesta_login,
            reverse("inicio"),
        )