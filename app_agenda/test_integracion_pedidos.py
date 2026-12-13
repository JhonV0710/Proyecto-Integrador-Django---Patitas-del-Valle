from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota
from app_pedidos import carrito as carrito_pedidos

from .models import Cita


Usuario = get_user_model()


class IntegracionAgendaCarritoTests(TestCase):
    """Comprueba que agendar un servicio lo incorpore al carrito."""

    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="laura",
            email="laura@correo.example",
            password="ClaveSegura#2026",
        )

        self.mascota = Mascota.objects.create(
            propietario=self.usuario,
            nombre="Rocky",
            especie="PERRO",
        )

        self.servicio = Servicio.objects.create(
            nombre="Baño y corte",
            tipo="PELUQUERIA",
            precio=65000,
            duracion_minutos=90,
            activo=True,
        )

        self.client.force_login(self.usuario)

    def fecha_futura(self):
        hoy = timezone.localdate()

        dias = (1 - hoy.weekday()) % 7

        if dias < 2:
            dias += 7

        fecha = hoy + timedelta(days=dias)

        return fecha.strftime("%Y-%m-%d")

    def agregar_cita_al_carrito(self, cita_id):
        request = RequestFactory().get("/")

        request.session = self.client.session
        request.user = self.usuario

        resultado = carrito_pedidos.agregar_cita(
            request,
            cita_id,
        )

        request.session.save()

        return resultado

    def test_agendar_agrega_servicio_al_carrito(self):
        respuesta = self.client.post(
            reverse(
                "agendar",
                args=[self.servicio.id],
            ),
            {
                "mascota": self.mascota.id,
                "fecha": self.fecha_futura(),
                "hora": "10:00",
                "observaciones": "",
            },
        )

        self.assertRedirects(
            respuesta,
            reverse("mis_citas"),
        )

        cita = Cita.objects.get()

        self.assertEqual(
            cita.precio_servicio,
            self.servicio.precio,
        )

        self.assertEqual(
            self.client.session["carrito_citas"],
            [cita.id],
        )

    def test_cita_conserva_precio_si_cambia_el_catalogo(self):
        self.client.post(
            reverse(
                "agendar",
                args=[self.servicio.id],
            ),
            {
                "mascota": self.mascota.id,
                "fecha": self.fecha_futura(),
                "hora": "10:00",
                "observaciones": "",
            },
        )

        cita = Cita.objects.get()

        self.servicio.precio = 90000
        self.servicio.save()

        cita.refresh_from_db()

        self.assertEqual(
            cita.precio_servicio,
            65000,
        )

    def test_cancelar_cita_la_retira_del_carrito(self):
        cita = Cita.objects.create(
            cliente=self.usuario,
            mascota=self.mascota,
            servicio=self.servicio,
            precio_servicio=self.servicio.precio,
            fecha_hora=timezone.now() + timedelta(days=3),
        )

        self.agregar_cita_al_carrito(cita.id)

        respuesta = self.client.post(
            reverse(
                "cancelar_cita",
                args=[cita.id],
            )
        )

        self.assertRedirects(
            respuesta,
            reverse("mis_citas"),
        )

        cita.refresh_from_db()

        self.assertEqual(
            cita.estado,
            "CANCELADA",
        )

        self.assertEqual(
            self.client.session.get("carrito_citas", []),
            [],
        )

    def test_no_se_agrega_cita_que_no_pertenece_al_usuario(self):
        otro_usuario = Usuario.objects.create_user(
            username="pedro",
            email="pedro@correo.example",
            password="ClaveSegura#2026",
        )

        otra_mascota = Mascota.objects.create(
            propietario=otro_usuario,
            nombre="Luna",
            especie="GATO",
        )

        cita_ajena = Cita.objects.create(
            cliente=otro_usuario,
            mascota=otra_mascota,
            servicio=self.servicio,
            precio_servicio=self.servicio.precio,
            fecha_hora=timezone.now() + timedelta(days=4),
        )

        resultado = self.agregar_cita_al_carrito(
            cita_ajena.id
        )

        self.assertFalse(resultado)

        self.assertEqual(
            self.client.session.get("carrito_citas", []),
            [],
        )

    def test_cita_repetida_no_se_duplica_en_el_carrito(self):
        cita = Cita.objects.create(
            cliente=self.usuario,
            mascota=self.mascota,
            servicio=self.servicio,
            precio_servicio=self.servicio.precio,
            fecha_hora=timezone.now() + timedelta(days=3),
        )

        self.agregar_cita_al_carrito(cita.id)
        self.agregar_cita_al_carrito(cita.id)

        self.assertEqual(
            self.client.session["carrito_citas"],
            [cita.id],
        )
