from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from app_agenda.models import Cita
from app_catalogo.models import Categoria, Producto, Servicio
from app_usuarios.models import Mascota

from . import carrito
from .models import DetallePedido, Pedido


Usuario = get_user_model()


class IntegracionServiciosPedidosTests(TestCase):
    """Comprueba la incorporación de servicios a los pedidos."""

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

        self.cita = Cita.objects.create(
            cliente=self.usuario,
            mascota=self.mascota,
            servicio=self.servicio,
            precio_servicio=Decimal("65000.00"),
            fecha_hora=timezone.now() + timedelta(days=3),
        )

        self.categoria = Categoria.objects.create(
            nombre="Alimentos",
        )

        self.producto = Producto.objects.create(
            nombre="Concentrado",
            precio=Decimal("100000.00"),
            stock=5,
            categoria=self.categoria,
        )

        self.client.force_login(self.usuario)

        self.datos_pedido = {
            "direccion_entrega": "",
            "metodo_pago": "CONTRAENTREGA",
            "notas": "",
        }

    def agregar_cita(self):
        request = RequestFactory().get("/")
        request.session = self.client.session
        request.user = self.usuario

        resultado = carrito.agregar_cita(
            request,
            self.cita.id,
        )

        request.session.save()

        return resultado

    def test_servicio_aparece_en_carrito_con_su_precio(self):
        self.assertTrue(self.agregar_cita())

        respuesta = self.client.get(
            reverse("ver_carrito")
        )

        self.assertEqual(respuesta.status_code, 200)

        self.assertEqual(
            len(respuesta.context["items_servicios"]),
            1,
        )

        self.assertEqual(
            respuesta.context["total_servicios"],
            Decimal("65000.00"),
        )

        self.assertEqual(
            respuesta.context["total"],
            Decimal("65000.00"),
        )

        self.assertContains(respuesta, "Baño y corte")
        self.assertContains(respuesta, "Rocky")

    def test_pedido_solo_con_servicio_no_exige_direccion(self):
        self.agregar_cita()

        respuesta = self.client.post(
            reverse("confirmar_pedido"),
            self.datos_pedido,
        )

        pedido = Pedido.objects.get()

        self.assertRedirects(
            respuesta,
            reverse("detalle_pedido", args=[pedido.id]),
        )

        self.assertEqual(
            pedido.total,
            Decimal("65000.00"),
        )

        self.assertEqual(
            pedido.direccion_entrega,
            "",
        )

        self.assertEqual(pedido.detalles.count(), 1)

        detalle = pedido.detalles.get()

        self.assertIsNone(detalle.producto)
        self.assertEqual(detalle.cita, self.cita)
        self.assertEqual(detalle.cantidad, 1)

        self.assertEqual(
            detalle.precio_unitario,
            Decimal("65000.00"),
        )

        self.assertEqual(
            self.client.session.get("carrito_citas", []),
            [],
        )

    def test_pedido_combina_producto_y_servicio(self):
        self.agregar_cita()

        self.client.post(
            reverse("agregar_al_carrito", args=[self.producto.id]),
            {"cantidad": 1},
        )

        datos = {
            **self.datos_pedido,
            "direccion_entrega": "Calle 10 # 20-30",
        }

        respuesta = self.client.post(
            reverse("confirmar_pedido"),
            datos,
        )

        pedido = Pedido.objects.get()

        self.assertRedirects(
            respuesta,
            reverse("detalle_pedido", args=[pedido.id]),
        )

        self.assertEqual(
            pedido.total,
            Decimal("165000.00"),
        )

        self.assertEqual(pedido.detalles.count(), 2)

        detalle_producto = pedido.detalles.get(
            producto=self.producto,
        )

        detalle_servicio = pedido.detalles.get(
            cita=self.cita,
        )

        self.assertEqual(
            detalle_producto.precio_unitario,
            Decimal("100000.00"),
        )

        self.assertEqual(
            detalle_servicio.precio_unitario,
            Decimal("65000.00"),
        )

        self.producto.refresh_from_db()

        self.assertEqual(self.producto.stock, 4)

    def test_cita_solo_puede_comprarse_una_vez(self):
        self.agregar_cita()
        self.agregar_cita()

        respuesta = self.client.post(
            reverse("confirmar_pedido"),
            self.datos_pedido,
        )

        pedido = Pedido.objects.get()

        self.assertRedirects(
            respuesta,
            reverse("detalle_pedido", args=[pedido.id]),
        )

        self.assertEqual(
            DetallePedido.objects.filter(cita=self.cita).count(),
            1,
        )

        self.assertFalse(self.agregar_cita())

    def test_servicio_conserva_precio_original_en_el_pedido(self):
        self.agregar_cita()

        self.servicio.precio = Decimal("95000.00")
        self.servicio.save()

        respuesta = self.client.post(
            reverse("confirmar_pedido"),
            self.datos_pedido,
        )

        pedido = Pedido.objects.get()

        self.assertRedirects(
            respuesta,
            reverse("detalle_pedido", args=[pedido.id]),
        )

        detalle = pedido.detalles.get(cita=self.cita)

        self.assertEqual(
            detalle.precio_unitario,
            Decimal("65000.00"),
        )

        self.assertEqual(
            pedido.total,
            Decimal("65000.00"),
        )

    def test_cita_cancelada_no_se_cobra(self):
        self.agregar_cita()

        self.cita.estado = "CANCELADA"
        self.cita.save(update_fields=["estado"])

        respuesta = self.client.get(
            reverse("ver_carrito")
        )

        self.assertEqual(respuesta.status_code, 200)

        self.assertEqual(
            respuesta.context["items_servicios"],
            [],
        )

        self.assertEqual(
            respuesta.context["total"],
            Decimal("0.00"),
        )

        self.assertEqual(Pedido.objects.count(), 0)

    def test_no_se_puede_incluir_cita_de_otro_cliente(self):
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

        otra_cita = Cita.objects.create(
            cliente=otro_usuario,
            mascota=otra_mascota,
            servicio=self.servicio,
            precio_servicio=Decimal("65000.00"),
            fecha_hora=timezone.now() + timedelta(days=5),
        )

        session = self.client.session
        session["carrito_citas"] = [otra_cita.id]
        session.save()

        respuesta = self.client.get(
            reverse("ver_carrito")
        )

        self.assertEqual(
            respuesta.context["items_servicios"],
            [],
        )

        self.assertEqual(
            self.client.session.get("carrito_citas", []),
            [],
        )

    def test_pedido_detalle_muestra_el_servicio(self):
        self.agregar_cita()

        self.client.post(
            reverse("confirmar_pedido"),
            self.datos_pedido,
        )

        pedido = Pedido.objects.get()

        respuesta = self.client.get(
            reverse("detalle_pedido", args=[pedido.id])
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Baño y corte")
        self.assertContains(respuesta, "Rocky")

    def test_quitar_servicio_del_carrito_cancela_la_cita(self):
        self.assertTrue(self.agregar_cita())

        respuesta = self.client.post(
            reverse(
                "quitar_cita_del_carrito",
                args=[self.cita.id],
            )
        )

        self.assertRedirects(
            respuesta,
            reverse("ver_carrito"),
        )

        self.cita.refresh_from_db()

        self.assertEqual(
            self.cita.estado,
            "CANCELADA",
        )

        self.assertEqual(
            self.client.session.get("carrito_citas", []),
            [],
        )

        respuesta_carrito = self.client.get(
            reverse("ver_carrito")
        )

        self.assertEqual(
            respuesta_carrito.context["items_servicios"],
            [],
        )

        self.assertEqual(
            respuesta_carrito.context["total"],
            Decimal("0.00"),
        )

    def test_vaciar_carrito_cancela_las_citas_incluidas(self):
        self.assertTrue(self.agregar_cita())

        respuesta = self.client.post(
            reverse("vaciar_carrito")
        )

        self.assertRedirects(
            respuesta,
            reverse("ver_carrito"),
        )

        self.cita.refresh_from_db()

        self.assertEqual(
            self.cita.estado,
            "CANCELADA",
        )

        self.assertEqual(
            self.client.session.get("carrito", {}),
            {},
        )

        self.assertEqual(
            self.client.session.get("carrito_citas", []),
            [],
        )

    def test_no_se_puede_retirar_una_cita_que_ya_tiene_pedido(self):
        pedido = Pedido.objects.create(
            cliente=self.usuario,
            direccion_entrega="",
            metodo_pago="CONTRAENTREGA",
            total=Decimal("65000.00"),
        )

        DetallePedido.objects.create(
            pedido=pedido,
            producto=None,
            cita=self.cita,
            nombre_producto="Servicio: Baño y corte",
            precio_unitario=Decimal("65000.00"),
            cantidad=1,
        )

        session = self.client.session
        session["carrito_citas"] = [self.cita.id]
        session.save()

        respuesta = self.client.post(
            reverse(
                "quitar_cita_del_carrito",
                args=[self.cita.id],
            )
        )

        self.assertEqual(
            respuesta.status_code,
            404,
        )

        self.cita.refresh_from_db()

        self.assertEqual(
            self.cita.estado,
            "SOLICITADA",
        )
