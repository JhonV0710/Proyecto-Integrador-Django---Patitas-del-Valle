from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail as django_mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .models import (
    IntentoRegistro,
    Mascota,
    Perfil,
    SolicitudVerificacionCorreo,
)
from .permisos import (
    ROL_ADMINISTRADOR,
    ROL_CLIENTE,
    crear_roles,
    es_administrador,
)


Usuario = get_user_model()


DATOS_REGISTRO = {
    "first_name": "Laura",
    "last_name": "Gómez",
    "username": "laura",
    "email": "laura@correo.example",
    "email_confirmacion": "laura@correo.example",
    "telefono": "3001234567",
    "direccion": "Calle 5 # 38-20",
    "barrio": "San Fernando",
    "password": "ClaveSegura#2026",
    "password2": "ClaveSegura#2026",
}


@override_settings(
    DEBUG=True,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="pruebas@patitas.example",
)
class RegistroTests(TestCase):
    """Comprueba el registro y la verificación del correo."""

    def setUp(self):
        django_mail.outbox = []

    def obtener_datos_verificacion(self, usuario):
        """Construye la ruta de verificación de un usuario."""

        uidb64 = urlsafe_base64_encode(
            force_bytes(usuario.pk)
        )

        token = default_token_generator.make_token(usuario)

        return {
            "uidb64": uidb64,
            "token": token,
        }

    def test_registro_valido_crea_usuario_inactivo_perfil_y_rol(self):
        respuesta = self.client.post(
            reverse("registro"),
            DATOS_REGISTRO,
        )

        self.assertRedirects(
            respuesta,
            reverse("login"),
        )

        usuario = Usuario.objects.get(username="laura")

        self.assertEqual(usuario.first_name, "Laura")
        self.assertEqual(usuario.last_name, "Gómez")
        self.assertEqual(usuario.email, "laura@correo.example")

        self.assertFalse(usuario.is_active)

        self.assertTrue(
            Perfil.objects.filter(
                usuario=usuario,
                telefono="3001234567",
                barrio="San Fernando",
            ).exists()
        )

        self.assertTrue(
            usuario.groups.filter(name=ROL_CLIENTE).exists()
        )

        self.assertTrue(
            SolicitudVerificacionCorreo.objects.filter(
                usuario=usuario,
            ).exists()
        )

        self.assertEqual(len(django_mail.outbox), 1)

        correo = django_mail.outbox[0]

        self.assertEqual(
            correo.to,
            ["laura@correo.example"],
        )

        self.assertIn(
            "Verifica tu cuenta de Patitas del Valle",
            correo.subject,
        )

        datos_verificacion = self.obtener_datos_verificacion(
            usuario
        )

        ruta = reverse(
            "verificar_correo",
            kwargs=datos_verificacion,
        )

        self.assertIn(ruta, correo.body)

        respuesta_perfil = self.client.get(
            reverse("perfil")
        )

        self.assertEqual(
            respuesta_perfil.status_code,
            302,
        )

    def test_verificacion_correcta_activa_cuenta_y_permite_login(self):
        self.client.post(
            reverse("registro"),
            DATOS_REGISTRO,
        )

        usuario = Usuario.objects.get(username="laura")

        self.assertFalse(usuario.is_active)

        datos_verificacion = self.obtener_datos_verificacion(
            usuario
        )

        respuesta = self.client.get(
            reverse(
                "verificar_correo",
                kwargs=datos_verificacion,
            )
        )

        self.assertRedirects(
            respuesta,
            reverse("login"),
        )

        usuario.refresh_from_db()

        self.assertTrue(usuario.is_active)

        self.assertFalse(
            SolicitudVerificacionCorreo.objects.filter(
                usuario=usuario,
            ).exists()
        )

        respuesta_perfil = self.client.get(
            reverse("perfil")
        )

        self.assertEqual(
            respuesta_perfil.status_code,
            302,
        )

        respuesta_login = self.client.post(
            reverse("login"),
            {
                "username": "laura",
                "password": "ClaveSegura#2026",
            },
        )

        self.assertRedirects(
            respuesta_login,
            reverse("inicio"),
        )

        respuesta_perfil = self.client.get(
            reverse("perfil")
        )

        self.assertEqual(
            respuesta_perfil.status_code,
            200,
        )

    def test_enlace_invalido_no_activa_la_cuenta(self):
        self.client.post(
            reverse("registro"),
            DATOS_REGISTRO,
        )

        usuario = Usuario.objects.get(username="laura")

        datos_verificacion = self.obtener_datos_verificacion(
            usuario
        )

        datos_verificacion["token"] = "token-invalido"

        respuesta = self.client.get(
            reverse(
                "verificar_correo",
                kwargs=datos_verificacion,
            )
        )

        self.assertRedirects(
            respuesta,
            reverse("login"),
        )

        usuario.refresh_from_db()

        self.assertFalse(usuario.is_active)

    def test_fallo_al_enviar_correo_no_crea_la_cuenta(self):
        with patch(
            "app_usuarios.views.send_mail",
            side_effect=OSError("Error simulado de SMTP"),
        ):
            respuesta = self.client.post(
                reverse("registro"),
                DATOS_REGISTRO,
            )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "No fue posible completar el registro",
        )

        self.assertFalse(
            Usuario.objects.filter(username="laura").exists()
        )

        self.assertFalse(
            Perfil.objects.exists()
        )

        self.assertFalse(
            SolicitudVerificacionCorreo.objects.exists()
        )

    def test_registro_limita_cinco_intentos_por_hora_por_ip(self):
        datos_invalidos = {
            "username": "",
            "first_name": "",
            "last_name": "",
            "email": "",
            "email_confirmacion": "",
            "telefono": "",
            "direccion": "",
            "barrio": "",
            "password": "",
            "password2": "",
        }

        for numero in range(5):
            respuesta = self.client.post(
                reverse("registro"),
                datos_invalidos,
            )

            self.assertEqual(
                respuesta.status_code,
                200,
            )

            self.assertNotContains(
                respuesta,
                "Has alcanzado el límite de cinco intentos",
            )

        self.assertEqual(
            IntentoRegistro.objects.filter(
                ip_address="127.0.0.1",
            ).count(),
            5,
        )

        sexta_respuesta = self.client.post(
            reverse("registro"),
            datos_invalidos,
        )

        self.assertEqual(
            sexta_respuesta.status_code,
            200,
        )

        self.assertContains(
            sexta_respuesta,
            "Has alcanzado el límite de cinco intentos",
        )

        # El sexto intento rechazado no se añade al contador.
        self.assertEqual(
            IntentoRegistro.objects.filter(
                ip_address="127.0.0.1",
            ).count(),
            5,
        )

        # Otra IP conserva su propio límite.
        respuesta_otra_ip = self.client.post(
            reverse("registro"),
            datos_invalidos,
            REMOTE_ADDR="192.0.2.10",
        )

        self.assertEqual(
            respuesta_otra_ip.status_code,
            200,
        )

        self.assertNotContains(
            respuesta_otra_ip,
            "Has alcanzado el límite de cinco intentos",
        )

        self.assertTrue(
            IntentoRegistro.objects.filter(
                ip_address="192.0.2.10",
            ).exists()
        )

    def test_correos_distintos_no_crean_usuario(self):
        datos = {
            **DATOS_REGISTRO,
            "email_confirmacion": "otro@correo.example",
        }

        respuesta = self.client.post(
            reverse("registro"),
            datos,
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "Los correos electrónicos no coinciden.",
        )

        self.assertFalse(
            Usuario.objects.filter(username="laura").exists()
        )

        self.assertEqual(
            Perfil.objects.count(),
            0,
        )

    def test_confirmacion_correo_obligatoria(self):
        datos = {
            **DATOS_REGISTRO,
        }

        datos.pop("email_confirmacion")

        respuesta = self.client.post(
            reverse("registro"),
            datos,
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "Debe confirmar el correo electrónico.",
        )

        self.assertFalse(
            Usuario.objects.filter(username="laura").exists()
        )

    def test_contrasenas_distintas_no_crean_usuario(self):
        datos = {
            **DATOS_REGISTRO,
            "password2": "OtraClave#2026",
        }

        respuesta = self.client.post(
            reverse("registro"),
            datos,
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "Las contraseñas no coinciden.",
        )

        self.assertFalse(
            Usuario.objects.filter(username="laura").exists()
        )

    def test_nombre_de_usuario_duplicado_es_rechazado(self):
        Usuario.objects.create_user(
            username="laura",
            email="otra@correo.example",
            password="ClaveSegura#2026",
        )

        respuesta = self.client.post(
            reverse("registro"),
            DATOS_REGISTRO,
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "Ese nombre de usuario ya está en uso.",
        )

        self.assertEqual(
            Usuario.objects.filter(username="laura").count(),
            1,
        )

    def test_correo_invalido_es_rechazado(self):
        datos = {
            **DATOS_REGISTRO,
            "email": "correo-sin-arroba",
        }

        respuesta = self.client.post(
            reverse("registro"),
            datos,
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "El correo electrónico no es válido.",
        )

        self.assertFalse(
            Usuario.objects.filter(username="laura").exists()
        )

    def test_correo_duplicado_es_rechazado(self):
        Usuario.objects.create_user(
            username="otro",
            email="laura@correo.example",
            password="ClaveSegura#2026",
        )

        respuesta = self.client.post(
            reverse("registro"),
            DATOS_REGISTRO,
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "Ya existe una cuenta con ese correo electrónico.",
        )

        self.assertFalse(
            Usuario.objects.filter(username="laura").exists()
        )

    def test_nombre_demasiado_corto_es_rechazado(self):
        datos = {
            **DATOS_REGISTRO,
            "first_name": "L",
        }

        respuesta = self.client.post(
            reverse("registro"),
            datos,
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "El nombre debe tener al menos 2 caracteres.",
        )

        self.assertFalse(
            Usuario.objects.filter(username="laura").exists()
        )

    def test_contrasena_muy_comun_es_rechazada(self):
        datos = {
            **DATOS_REGISTRO,
            "password": "12345678",
            "password2": "12345678",
        }

        respuesta = self.client.post(
            reverse("registro"),
            datos,
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertFalse(
            Usuario.objects.filter(username="laura").exists()
        )


class SesionTests(TestCase):
    """Comprueba el inicio y cierre de sesión."""

    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="carlos",
            email="carlos@correo.example",
            password="ClaveSegura#2026",
            first_name="Carlos",
        )

    def test_login_correcto(self):
        respuesta = self.client.post(
            reverse("login"),
            {
                "username": "carlos",
                "password": "ClaveSegura#2026",
            },
        )

        self.assertRedirects(
            respuesta,
            reverse("inicio"),
        )

        self.assertEqual(
            self.client.get(reverse("perfil")).status_code,
            200,
        )

    def test_login_usuario_no_verificado_es_rechazado(self):
        self.usuario.is_active = False
        self.usuario.save(update_fields=["is_active"])

        SolicitudVerificacionCorreo.objects.create(
            usuario=self.usuario,
        )

        respuesta = self.client.post(
            reverse("login"),
            {
                "username": "carlos",
                "password": "ClaveSegura#2026",
            },
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "Tu cuenta aún no está verificada",
        )

        self.assertEqual(
            self.client.get(reverse("perfil")).status_code,
            302,
        )

    def test_login_incorrecto_muestra_error(self):
        respuesta = self.client.post(
            reverse("login"),
            {
                "username": "carlos",
                "password": "clave_incorrecta",
            },
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "Usuario o contraseña incorrectos.",
        )

    def test_perfil_protegido_redirige_al_login(self):
        respuesta = self.client.get(
            reverse("perfil")
        )

        destino = (
            f"{reverse('login')}?next={reverse('perfil')}"
        )

        self.assertRedirects(
            respuesta,
            destino,
        )

    def test_login_vuelve_a_la_pagina_solicitada(self):
        destino = reverse("perfil")

        respuesta = self.client.post(
            reverse("login"),
            {
                "username": "carlos",
                "password": "ClaveSegura#2026",
                "next": destino,
            },
        )

        self.assertRedirects(
            respuesta,
            destino,
        )

    def test_login_no_redirige_a_sitios_externos(self):
        respuesta = self.client.post(
            reverse("login"),
            {
                "username": "carlos",
                "password": "ClaveSegura#2026",
                "next": "https://sitio-malicioso.example/",
            },
        )

        self.assertRedirects(
            respuesta,
            reverse("inicio"),
        )

    def test_logout_solo_acepta_post(self):
        self.client.force_login(self.usuario)

        respuesta_get = self.client.get(
            reverse("logout")
        )

        self.assertEqual(
            respuesta_get.status_code,
            405,
        )

        respuesta_post = self.client.post(
            reverse("logout")
        )

        self.assertRedirects(
            respuesta_post,
            reverse("inicio"),
        )

        respuesta_perfil = self.client.get(
            reverse("perfil")
        )

        self.assertEqual(
            respuesta_perfil.status_code,
            302,
        )


class RolesTests(TestCase):
    """Comprueba los grupos y el acceso al panel de administración."""

    def setUp(self):
        self.rol_cliente, self.rol_admin = crear_roles()

        self.cliente = Usuario.objects.create_user(
            username="cliente",
            email="cliente@correo.example",
            password="ClaveSegura#2026",
        )

        self.cliente.groups.add(self.rol_cliente)

        self.admin = Usuario.objects.create_user(
            username="admin1",
            email="admin@correo.example",
            password="ClaveSegura#2026",
            is_staff=True,
        )

        self.admin.groups.add(self.rol_admin)

    def test_crear_roles_es_idempotente(self):
        crear_roles()
        crear_roles()

        cantidad = self.cliente.groups.filter(
            name__in=[
                ROL_CLIENTE,
                ROL_ADMINISTRADOR,
            ]
        ).count()

        self.assertEqual(
            cantidad,
            1,
        )

    def test_es_administrador_distingue_los_roles(self):
        self.assertTrue(
            es_administrador(self.admin)
        )

        self.assertFalse(
            es_administrador(self.cliente)
        )

    def test_superusuario_es_administrador(self):
        superusuario = Usuario.objects.create_superuser(
            username="superadmin",
            email="superadmin@correo.example",
            password="ClaveSegura#2026",
        )

        self.assertTrue(
            es_administrador(superusuario)
        )

    def test_cliente_no_puede_entrar_al_panel_admin(self):
        self.client.force_login(self.cliente)

        url = reverse(
            "admin:app_catalogo_producto_changelist"
        )

        respuesta = self.client.get(url)

        self.assertEqual(
            respuesta.status_code,
            302,
        )

    def test_administrador_puede_entrar_a_gestionar_productos(self):
        self.client.force_login(self.admin)

        url = reverse(
            "admin:app_catalogo_producto_changelist"
        )

        respuesta = self.client.get(url)

        self.assertEqual(
            respuesta.status_code,
            200,
        )


class MascotasTests(TestCase):
    """Comprueba el perfil y el registro de mascotas."""

    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="ana",
            email="ana@correo.example",
            password="ClaveSegura#2026",
        )

        self.otro_usuario = Usuario.objects.create_user(
            username="pedro",
            email="pedro@correo.example",
            password="ClaveSegura#2026",
        )

    def test_perfil_exige_iniciar_sesion(self):
        respuesta = self.client.get(
            reverse("perfil")
        )

        self.assertEqual(
            respuesta.status_code,
            302,
        )

        self.assertIn(
            reverse("login"),
            respuesta.url,
        )

    def test_perfil_muestra_solo_las_mascotas_del_usuario(self):
        Mascota.objects.create(
            propietario=self.usuario,
            nombre="Rocky",
            especie="PERRO",
        )

        Mascota.objects.create(
            propietario=self.otro_usuario,
            nombre="Luna",
            especie="GATO",
        )

        self.client.force_login(self.usuario)

        respuesta = self.client.get(
            reverse("perfil")
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(respuesta, "Rocky")
        self.assertNotContains(respuesta, "Luna")

    def test_registrar_mascota_correctamente(self):
        self.client.force_login(self.usuario)

        respuesta = self.client.post(
            reverse("nueva_mascota"),
            {
                "nombre": "Rocky",
                "especie": "PERRO",
                "raza": "Labrador",
                "edad_anios": "3",
            },
        )

        self.assertRedirects(
            respuesta,
            reverse("perfil"),
        )

        mascota = Mascota.objects.get(
            nombre="Rocky"
        )

        self.assertEqual(
            mascota.propietario,
            self.usuario,
        )

        self.assertEqual(
            mascota.especie,
            "PERRO",
        )

        self.assertEqual(
            mascota.edad_anios,
            3,
        )

    def test_no_permite_edad_no_numerica(self):
        self.client.force_login(self.usuario)

        respuesta = self.client.post(
            reverse("nueva_mascota"),
            {
                "nombre": "Rocky",
                "especie": "PERRO",
                "raza": "Labrador",
                "edad_anios": "tres",
            },
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "La edad debe ser un número entero entre 0 y 40.",
        )

        self.assertEqual(
            Mascota.objects.count(),
            0,
        )

    def test_no_permite_edad_superior_a_40(self):
        self.client.force_login(self.usuario)

        respuesta = self.client.post(
            reverse("nueva_mascota"),
            {
                "nombre": "Rocky",
                "especie": "PERRO",
                "raza": "Labrador",
                "edad_anios": "45",
            },
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "La edad debe estar entre 0 y 40 años.",
        )

        self.assertEqual(
            Mascota.objects.count(),
            0,
        )

    def test_no_permite_especie_invalida(self):
        self.client.force_login(self.usuario)

        respuesta = self.client.post(
            reverse("nueva_mascota"),
            {
                "nombre": "Rocky",
                "especie": "DRAGON",
                "raza": "",
                "edad_anios": "3",
            },
        )

        self.assertEqual(
            respuesta.status_code,
            200,
        )

        self.assertContains(
            respuesta,
            "Seleccione una especie válida.",
        )

        self.assertEqual(
            Mascota.objects.count(),
            0,
        )


class LimpiezaRegistrosTests(TestCase):
    """Comprueba la eliminación de cuentas pendientes vencidas."""

    def crear_usuario(
        self,
        username,
        email,
        activo=False,
        solicitud=True,
        protegido=False,
        dias_antiguedad=4,
    ):
        usuario = Usuario.objects.create_user(
            username=username,
            email=email,
            password="ClaveSegura#2026",
            is_active=activo,
        )

        if solicitud:
            registro = SolicitudVerificacionCorreo.objects.create(
                usuario=usuario,
                excluir_de_limpieza=protegido,
            )

            fecha = (
                timezone.now()
                - timedelta(days=dias_antiguedad)
            )

            SolicitudVerificacionCorreo.objects.filter(
                pk=registro.pk
            ).update(
                creado_en=fecha
            )

        return usuario

    def test_limpieza_respeta_cuentas_protegidas_y_activas(self):
        # Debe eliminarse: cuenta pendiente, vencida y sin protección.
        vencida = self.crear_usuario(
            username="vencida",
            email="vencida@correo.example",
        )

        # Debe conservarse: marcada para excluirla de la limpieza.
        protegida = self.crear_usuario(
            username="protegida",
            email="protegida@correo.example",
            protegido=True,
        )

        # Debe conservarse: desactivada, pero sin solicitud pendiente.
        desactivada_admin = self.crear_usuario(
            username="desactivada",
            email="desactivada@correo.example",
            solicitud=False,
        )

        # Debe conservarse: cuenta activa.
        # Su solicitud obsoleta puede eliminarse.
        activa = self.crear_usuario(
            username="activa",
            email="activa@correo.example",
            activo=True,
        )

        # Debe conservarse: solicitud todavía dentro de los tres días.
        reciente = self.crear_usuario(
            username="reciente",
            email="reciente@correo.example",
            dias_antiguedad=1,
        )

        salida = StringIO()

        call_command(
            "limpiar_registros_pendientes",
            stdout=salida,
        )

        self.assertFalse(
            Usuario.objects.filter(pk=vencida.pk).exists()
        )

        self.assertTrue(
            Usuario.objects.filter(pk=protegida.pk).exists()
        )

        self.assertTrue(
            Usuario.objects.filter(
                pk=desactivada_admin.pk
            ).exists()
        )

        self.assertTrue(
            Usuario.objects.filter(pk=activa.pk).exists()
        )

        self.assertFalse(
            SolicitudVerificacionCorreo.objects.filter(
                usuario=activa
            ).exists()
        )

        self.assertTrue(
            Usuario.objects.filter(pk=reciente.pk).exists()
        )

        self.assertIn(
            "Limpieza finalizada",
            salida.getvalue(),
        )

    def test_limpieza_elimina_intentos_antiguos_y_conserva_recientes(self):
        intento_antiguo = IntentoRegistro.objects.create(
            ip_address="192.0.2.20",
        )

        intento_reciente = IntentoRegistro.objects.create(
            ip_address="192.0.2.21",
        )

        fecha_antigua = (
            timezone.now()
            - timedelta(days=2)
        )

        IntentoRegistro.objects.filter(
            pk=intento_antiguo.pk
        ).update(
            creado_en=fecha_antigua
        )

        call_command(
            "limpiar_registros_pendientes",
            stdout=StringIO(),
        )

        self.assertFalse(
            IntentoRegistro.objects.filter(
                pk=intento_antiguo.pk
            ).exists()
        )

        self.assertTrue(
            IntentoRegistro.objects.filter(
                pk=intento_reciente.pk
            ).exists()
        )
