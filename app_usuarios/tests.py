
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Mascota, Perfil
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


class RegistroTests(TestCase):
    """Comprueba el registro de nuevos clientes."""

    def test_registro_valido_crea_usuario_perfil_y_rol(self):
        respuesta = self.client.post(
            reverse("registro"),
            DATOS_REGISTRO,
        )

        self.assertRedirects(respuesta, reverse("inicio"))

        usuario = Usuario.objects.get(username="laura")

        self.assertEqual(usuario.first_name, "Laura")
        self.assertEqual(usuario.last_name, "Gómez")
        self.assertEqual(usuario.email, "laura@correo.example")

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

        # El registro también inicia la sesión del nuevo usuario.
        respuesta_perfil = self.client.get(reverse("perfil"))
        self.assertEqual(respuesta_perfil.status_code, 200)

    def test_correos_distintos_no_crean_usuario(self):
        datos = {
            **DATOS_REGISTRO,
            "email_confirmacion": "otro@correo.example",
        }

        respuesta = self.client.post(
            reverse("registro"),
            datos,
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Los correos electrónicos no coinciden.",
        )
        self.assertFalse(
            Usuario.objects.filter(username="laura").exists()
        )
        self.assertEqual(Perfil.objects.count(), 0)

    def test_confirmacion_correo_obligatoria(self):
        datos = {
            **DATOS_REGISTRO,
        }
        datos.pop("email_confirmacion")

        respuesta = self.client.post(
            reverse("registro"),
            datos,
        )

        self.assertEqual(respuesta.status_code, 200)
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

        self.assertEqual(respuesta.status_code, 200)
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

        self.assertEqual(respuesta.status_code, 200)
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

        self.assertEqual(respuesta.status_code, 200)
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

        self.assertEqual(respuesta.status_code, 200)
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

        self.assertEqual(respuesta.status_code, 200)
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

        self.assertEqual(respuesta.status_code, 200)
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

        self.assertRedirects(respuesta, reverse("inicio"))
        self.assertEqual(
            self.client.get(reverse("perfil")).status_code,
            200,
        )

    def test_login_incorrecto_muestra_error(self):
        respuesta = self.client.post(
            reverse("login"),
            {
                "username": "carlos",
                "password": "clave_incorrecta",
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Usuario o contraseña incorrectos.",
        )

    def test_perfil_protegido_redirige_al_login(self):
        respuesta = self.client.get(reverse("perfil"))

        destino = (
            f"{reverse('login')}?next={reverse('perfil')}"
        )

        self.assertRedirects(respuesta, destino)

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

        self.assertRedirects(respuesta, destino)

    def test_login_no_redirige_a_sitios_externos(self):
        respuesta = self.client.post(
            reverse("login"),
            {
                "username": "carlos",
                "password": "ClaveSegura#2026",
                "next": "https://sitio-malicioso.example/",
            },
        )

        self.assertRedirects(respuesta, reverse("inicio"))

    def test_logout_solo_acepta_post(self):
        self.client.force_login(self.usuario)

        respuesta_get = self.client.get(reverse("logout"))
        self.assertEqual(respuesta_get.status_code, 405)

        respuesta_post = self.client.post(reverse("logout"))
        self.assertRedirects(respuesta_post, reverse("inicio"))

        respuesta_perfil = self.client.get(reverse("perfil"))
        self.assertEqual(respuesta_perfil.status_code, 302)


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
            name__in=[ROL_CLIENTE, ROL_ADMINISTRADOR]
        ).count()

        self.assertEqual(cantidad, 1)

    def test_es_administrador_distingue_los_roles(self):
        self.assertTrue(es_administrador(self.admin))
        self.assertFalse(es_administrador(self.cliente))

    def test_superusuario_es_administrador(self):
        superusuario = Usuario.objects.create_superuser(
            username="superadmin",
            email="superadmin@correo.example",
            password="ClaveSegura#2026",
        )

        self.assertTrue(es_administrador(superusuario))

    def test_cliente_no_puede_entrar_al_panel_admin(self):
        self.client.force_login(self.cliente)

        url = reverse("admin:app_catalogo_producto_changelist")
        respuesta = self.client.get(url)

        self.assertEqual(respuesta.status_code, 302)

    def test_administrador_puede_entrar_a_gestionar_productos(self):
        self.client.force_login(self.admin)

        url = reverse("admin:app_catalogo_producto_changelist")
        respuesta = self.client.get(url)

        self.assertEqual(respuesta.status_code, 200)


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
        respuesta = self.client.get(reverse("perfil"))

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("login"), respuesta.url)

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

        respuesta = self.client.get(reverse("perfil"))

        self.assertEqual(respuesta.status_code, 200)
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

        self.assertRedirects(respuesta, reverse("perfil"))

        mascota = Mascota.objects.get(nombre="Rocky")

        self.assertEqual(mascota.propietario, self.usuario)
        self.assertEqual(mascota.especie, "PERRO")
        self.assertEqual(mascota.edad_anios, 3)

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

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "La edad debe ser un número entero entre 0 y 40.",
        )
        self.assertEqual(Mascota.objects.count(), 0)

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

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "La edad debe estar entre 0 y 40 años.",
        )
        self.assertEqual(Mascota.objects.count(), 0)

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

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Seleccione una especie válida.",
        )
        self.assertEqual(Mascota.objects.count(), 0)
