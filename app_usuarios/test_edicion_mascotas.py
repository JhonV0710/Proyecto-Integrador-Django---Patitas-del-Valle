from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app_usuarios.models import Mascota


Usuario = get_user_model()


class EdicionMascotasTests(TestCase):
    """Comprueba la edición y protección de las mascotas."""

    def setUp(self):
        self.propietario = Usuario.objects.create_user(
            username="dueno",
            email="dueno@correo.example",
            password="ClaveSegura#2026",
        )

        self.otro_usuario = Usuario.objects.create_user(
            username="otro",
            email="otro@correo.example",
            password="ClaveSegura#2026",
        )

        self.mascota = Mascota.objects.create(
            propietario=self.propietario,
            nombre="Max",
            especie="PERRO",
            raza="Labrador",
            edad_anios=3,
        )

        self.mascota_otro_usuario = Mascota.objects.create(
            propietario=self.otro_usuario,
            nombre="Luna",
            especie="GATO",
            raza="Siames",
            edad_anios=2,
        )

        self.client.force_login(self.propietario)

    def obtener_url_edicion(self, mascota_id=None):
        """Construye la URL de edición de una mascota."""

        if mascota_id is None:
            mascota_id = self.mascota.pk

        return reverse(
            "editar_mascota",
            kwargs={"mascota_id": mascota_id},
        )

    def datos_formulario(self, **cambios):
        """Genera un formulario válido para las pruebas."""

        datos = {
            "nombre": "Max",
            "especie": "PERRO",
            "raza": "Labrador",
            "edad_anios": "3",
        }

        datos.update(cambios)

        return datos

    def test_edicion_requiere_inicio_de_sesion(self):
        self.client.logout()

        respuesta = self.client.get(
            self.obtener_url_edicion(),
        )

        self.assertEqual(respuesta.status_code, 302)

    def test_propietario_puede_consultar_formulario_de_edicion(self):
        respuesta = self.client.get(
            self.obtener_url_edicion(),
        )

        self.assertEqual(respuesta.status_code, 200)

        self.assertContains(respuesta, "Editar mascota")
        self.assertContains(respuesta, "Max")
        self.assertContains(respuesta, "Labrador")

    def test_propietario_puede_editar_su_mascota(self):
        respuesta = self.client.post(
            self.obtener_url_edicion(),
            self.datos_formulario(
                nombre="Maximus",
                especie="GATO",
                raza="Criollo",
                edad_anios="5",
            ),
        )

        self.assertRedirects(
            respuesta,
            reverse("perfil"),
        )

        self.mascota.refresh_from_db()

        self.assertEqual(self.mascota.nombre, "Maximus")
        self.assertEqual(self.mascota.especie, "GATO")
        self.assertEqual(self.mascota.raza, "Criollo")
        self.assertEqual(self.mascota.edad_anios, 5)

        # El propietario original no debe modificarse.
        self.assertEqual(
            self.mascota.propietario_id,
            self.propietario.pk,
        )

    def test_no_puede_consultar_mascota_de_otro_usuario(self):
        respuesta = self.client.get(
            self.obtener_url_edicion(
                self.mascota_otro_usuario.pk,
            ),
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_no_puede_modificar_mascota_de_otro_usuario(self):
        respuesta = self.client.post(
            self.obtener_url_edicion(
                self.mascota_otro_usuario.pk,
            ),
            self.datos_formulario(
                nombre="Mascota modificada",
                especie="PERRO",
                raza="Otra raza",
                edad_anios="10",
            ),
        )

        self.assertEqual(respuesta.status_code, 404)

        self.mascota_otro_usuario.refresh_from_db()

        self.assertEqual(
            self.mascota_otro_usuario.nombre,
            "Luna",
        )
        self.assertEqual(
            self.mascota_otro_usuario.especie,
            "GATO",
        )
        self.assertEqual(
            self.mascota_otro_usuario.raza,
            "Siames",
        )
        self.assertEqual(
            self.mascota_otro_usuario.edad_anios,
            2,
        )

    def test_rechaza_nombre_vacio(self):
        respuesta = self.client.post(
            self.obtener_url_edicion(),
            self.datos_formulario(nombre="   "),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "El nombre de la mascota es obligatorio.",
        )

        self.mascota.refresh_from_db()
        self.assertEqual(self.mascota.nombre, "Max")

    def test_rechaza_nombre_mayor_de_60_caracteres(self):
        respuesta = self.client.post(
            self.obtener_url_edicion(),
            self.datos_formulario(nombre="A" * 61),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "El nombre no puede superar los 60 caracteres.",
        )

        self.mascota.refresh_from_db()
        self.assertEqual(self.mascota.nombre, "Max")

    def test_rechaza_especie_no_valida(self):
        respuesta = self.client.post(
            self.obtener_url_edicion(),
            self.datos_formulario(especie="CABALLO"),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Seleccione una especie válida.",
        )

        self.mascota.refresh_from_db()
        self.assertEqual(self.mascota.especie, "PERRO")

    def test_rechaza_raza_mayor_de_60_caracteres(self):
        respuesta = self.client.post(
            self.obtener_url_edicion(),
            self.datos_formulario(raza="A" * 61),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "La raza no puede superar los 60 caracteres.",
        )

        self.mascota.refresh_from_db()
        self.assertEqual(self.mascota.raza, "Labrador")

    def test_rechaza_edad_con_letras(self):
        respuesta = self.client.post(
            self.obtener_url_edicion(),
            self.datos_formulario(edad_anios="tres"),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "La edad debe ser un número entero entre 0 y 40.",
        )

        self.mascota.refresh_from_db()
        self.assertEqual(self.mascota.edad_anios, 3)

    def test_rechaza_edad_negativa(self):
        respuesta = self.client.post(
            self.obtener_url_edicion(),
            self.datos_formulario(edad_anios="-1"),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "La edad debe ser un número entero entre 0 y 40.",
        )

        self.mascota.refresh_from_db()
        self.assertEqual(self.mascota.edad_anios, 3)

    def test_rechaza_edad_mayor_de_40(self):
        respuesta = self.client.post(
            self.obtener_url_edicion(),
            self.datos_formulario(edad_anios="41"),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "La edad debe estar entre 0 y 40 años.",
        )

        self.mascota.refresh_from_db()
        self.assertEqual(self.mascota.edad_anios, 3)

    def test_perfil_muestra_solo_mascotas_del_usuario(self):
        respuesta = self.client.get(
            reverse("perfil"),
        )

        self.assertEqual(respuesta.status_code, 200)

        self.assertContains(respuesta, "Max")
        self.assertNotContains(respuesta, "Luna")

        self.assertContains(
            respuesta,
            reverse(
                "editar_mascota",
                kwargs={"mascota_id": self.mascota.pk},
            ),
        )

        self.assertNotContains(
            respuesta,
            reverse(
                "editar_mascota",
                kwargs={
                    "mascota_id": self.mascota_otro_usuario.pk,
                },
            ),
        )