from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app_catalogo.models import Categoria, Producto

from .models import DetallePedido, Pedido


Usuario = get_user_model()


class BasePedidosTests(TestCase):
    """Datos comunes para las pruebas del carrito y los pedidos."""

    def setUp(self):
        self.categoria = Categoria.objects.create(
            nombre="Alimento",
            descripcion="Alimentos para mascotas",
        )

        self.concentrado = Producto.objects.create(
            nombre="Concentrado",
            descripcion="Alimento para perros",
            precio=Decimal("100000.00"),
            stock=5,
            categoria=self.categoria,
        )

        self.snack = Producto.objects.create(
            nombre="Snack",
            descripcion="Premios para mascotas",
            precio=Decimal("20000.00"),
            stock=2,
            categoria=self.categoria,
        )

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

    def agregar(self, producto, cantidad=1):
        """Envía una petición para agregar un producto al carrito."""
        return self.client.post(
            reverse("agregar_al_carrito", args=[producto.id]),
            {"cantidad": cantidad},
        )


class CarritoTests(BasePedidosTests):
    """Comprueba las operaciones del carrito de compras."""

    def test_agregar_guarda_producto_y_cantidad_en_sesion(self):
        respuesta = self.agregar(self.concentrado, 2)

        self.assertRedirects(respuesta, reverse("ver_carrito"))
        self.assertEqual(
            self.client.session["carrito"],
            {str(self.concentrado.id): 2},
        )

    def test_no_permite_superar_el_stock_al_agregar(self):
        self.agregar(self.snack, 2)

        respuesta = self.agregar(self.snack, 1)

        self.assertRedirects(
            respuesta,
            reverse("detalle_producto", args=[self.snack.id]),
        )
        self.assertEqual(
            self.client.session["carrito"],
            {str(self.snack.id): 2},
        )

    def test_agregar_solo_acepta_post(self):
        respuesta = self.client.get(
            reverse(
                "agregar_al_carrito",
                args=[self.concentrado.id],
            )
        )

        self.assertEqual(respuesta.status_code, 405)

    def test_cantidad_invalida_se_convierte_en_uno(self):
        respuesta = self.client.post(
            reverse(
                "agregar_al_carrito",
                args=[self.concentrado.id],
            ),
            {"cantidad": "abc"},
        )

        self.assertRedirects(respuesta, reverse("ver_carrito"))
        self.assertEqual(
            self.client.session["carrito"],
            {str(self.concentrado.id): 1},
        )

    def test_no_permite_agregar_producto_no_disponible(self):
        self.concentrado.disponible = False
        self.concentrado.save()

        respuesta = self.agregar(self.concentrado)

        self.assertEqual(respuesta.status_code, 404)
        self.assertNotIn("carrito", self.client.session)

    def test_actualizar_y_quitar_producto(self):
        self.agregar(self.concentrado, 1)

        respuesta_actualizar = self.client.post(
            reverse(
                "actualizar_carrito",
                args=[self.concentrado.id],
            ),
            {"cantidad": 4},
        )

        self.assertRedirects(
            respuesta_actualizar,
            reverse("ver_carrito"),
        )
        self.assertEqual(
            self.client.session["carrito"],
            {str(self.concentrado.id): 4},
        )

        respuesta_quitar = self.client.post(
            reverse(
                "quitar_del_carrito",
                args=[self.concentrado.id],
            )
        )

        self.assertRedirects(
            respuesta_quitar,
            reverse("ver_carrito"),
        )
        self.assertEqual(self.client.session["carrito"], {})

    def test_actualizar_no_permite_superar_el_stock(self):
        self.agregar(self.snack, 1)

        respuesta = self.client.post(
            reverse(
                "actualizar_carrito",
                args=[self.snack.id],
            ),
            {"cantidad": 3},
        )

        self.assertRedirects(respuesta, reverse("ver_carrito"))
        self.assertEqual(
            self.client.session["carrito"],
            {str(self.snack.id): 1},
        )

    def test_actualizar_con_cantidad_cero_elimina_producto(self):
        self.agregar(self.concentrado, 2)

        self.client.post(
            reverse(
                "actualizar_carrito",
                args=[self.concentrado.id],
            ),
            {"cantidad": 0},
        )

        self.assertEqual(self.client.session["carrito"], {})

    def test_actualizar_elimina_producto_sin_inventario(self):
        self.agregar(self.concentrado, 1)

        self.concentrado.stock = 0
        self.concentrado.save()

        self.client.post(
            reverse(
                "actualizar_carrito",
                args=[self.concentrado.id],
            ),
            {"cantidad": 1},
        )

        self.assertEqual(self.client.session["carrito"], {})

    def test_quitar_solo_acepta_post(self):
        respuesta = self.client.get(
            reverse(
                "quitar_del_carrito",
                args=[self.concentrado.id],
            )
        )

        self.assertEqual(respuesta.status_code, 405)

    def test_vaciar_carrito(self):
        self.agregar(self.concentrado, 2)
        self.agregar(self.snack, 1)

        respuesta = self.client.post(
            reverse("vaciar_carrito")
        )

        self.assertRedirects(respuesta, reverse("ver_carrito"))
        self.assertEqual(self.client.session["carrito"], {})

    def test_pagina_del_carrito_calcula_total(self):
        self.agregar(self.concentrado, 2)
        self.agregar(self.snack, 1)

        respuesta = self.client.get(reverse("ver_carrito"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            respuesta.context["total"],
            Decimal("220000.00"),
        )

    def test_contador_del_menu_cuenta_unidades(self):
        self.agregar(self.concentrado, 2)
        self.agregar(self.snack, 1)

        respuesta = self.client.get(reverse("ver_carrito"))

        self.assertEqual(
            respuesta.context["carrito_cantidad"],
            3,
        )

    def test_carrito_retira_producto_que_deja_de_estar_disponible(self):
        sesion = self.client.session
        sesion["carrito"] = {
            str(self.concentrado.id): 2,
        }
        sesion.save()

        self.concentrado.disponible = False
        self.concentrado.save()

        respuesta = self.client.get(reverse("ver_carrito"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["items"], [])
        self.assertEqual(
            respuesta.context["total"],
            Decimal("0"),
        )
        self.assertEqual(self.client.session["carrito"], {})


class PedidoTests(BasePedidosTests):
    """Comprueba la confirmación y consulta de pedidos."""

    DATOS_ENTREGA = {
        "direccion_entrega": "Carrera 100 # 14-20",
        "metodo_pago": "CONTRAENTREGA",
        "notas": "",
    }

    def crear_pedido(self, cliente, direccion="Calle 10 # 20-30"):
        """Crea un pedido de prueba directamente en la base de datos."""
        return Pedido.objects.create(
            cliente=cliente,
            direccion_entrega=direccion,
            metodo_pago="CONTRAENTREGA",
            total=Decimal("100000.00"),
        )

    def test_confirmar_pedido_exige_iniciar_sesion(self):
        respuesta = self.client.get(
            reverse("confirmar_pedido")
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("login"), respuesta.url)

    def test_carrito_vacio_no_permite_confirmar(self):
        self.client.force_login(self.usuario)

        respuesta = self.client.get(
            reverse("confirmar_pedido")
        )

        self.assertRedirects(
            respuesta,
            reverse("lista_productos"),
        )
        self.assertEqual(Pedido.objects.count(), 0)

    def test_confirmar_pedido_muestra_resumen(self):
        self.client.force_login(self.usuario)
        self.agregar(self.concentrado, 1)

        respuesta = self.client.get(
            reverse("confirmar_pedido")
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            respuesta.context["total"],
            Decimal("100000.00"),
        )

    def test_pedido_exitoso_guarda_detalles_descuenta_stock_y_vacia_carrito(self):
        self.client.force_login(self.usuario)

        self.agregar(self.concentrado, 2)
        self.agregar(self.snack, 1)

        respuesta = self.client.post(
            reverse("confirmar_pedido"),
            self.DATOS_ENTREGA,
        )

        pedido = Pedido.objects.get()

        self.assertRedirects(
            respuesta,
            reverse("detalle_pedido", args=[pedido.id]),
        )

        self.assertEqual(pedido.cliente, self.usuario)
        self.assertEqual(
            pedido.direccion_entrega,
            self.DATOS_ENTREGA["direccion_entrega"],
        )
        self.assertEqual(
            pedido.metodo_pago,
            "CONTRAENTREGA",
        )
        self.assertEqual(
            pedido.total,
            Decimal("220000.00"),
        )
        self.assertEqual(pedido.detalles.count(), 2)

        detalle_concentrado = pedido.detalles.get(
            producto=self.concentrado
        )
        self.assertEqual(detalle_concentrado.cantidad, 2)
        self.assertEqual(
            detalle_concentrado.precio_unitario,
            Decimal("100000.00"),
        )

        self.concentrado.refresh_from_db()
        self.snack.refresh_from_db()

        self.assertEqual(self.concentrado.stock, 3)
        self.assertEqual(self.snack.stock, 1)
        self.assertEqual(self.client.session["carrito"], {})

    def test_precio_queda_guardado_en_el_detalle_del_pedido(self):
        self.client.force_login(self.usuario)
        self.agregar(self.concentrado, 1)

        self.client.post(
            reverse("confirmar_pedido"),
            self.DATOS_ENTREGA,
        )

        self.concentrado.precio = Decimal("999999.00")
        self.concentrado.save()

        pedido = Pedido.objects.get()
        detalle = pedido.detalles.get()

        self.assertEqual(
            detalle.precio_unitario,
            Decimal("100000.00"),
        )
        self.assertEqual(
            detalle.nombre_producto,
            "Concentrado",
        )

    def test_direccion_de_entrega_es_obligatoria(self):
        self.client.force_login(self.usuario)
        self.agregar(self.concentrado, 1)

        datos = {
            **self.DATOS_ENTREGA,
            "direccion_entrega": "",
        }

        respuesta = self.client.post(
            reverse("confirmar_pedido"),
            datos,
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "La dirección de entrega es obligatoria.",
        )
        self.assertEqual(Pedido.objects.count(), 0)
        self.assertEqual(
            self.client.session["carrito"],
            {str(self.concentrado.id): 1},
        )

    def test_metodo_de_pago_invalido_no_crea_pedido(self):
        self.client.force_login(self.usuario)
        self.agregar(self.concentrado, 1)

        datos = {
            **self.DATOS_ENTREGA,
            "metodo_pago": "CRIPTOMONEDAS",
        }

        respuesta = self.client.post(
            reverse("confirmar_pedido"),
            datos,
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Seleccione un método de pago válido.",
        )
        self.assertEqual(Pedido.objects.count(), 0)

    def test_direccion_demasiado_larga_no_crea_pedido(self):
        self.client.force_login(self.usuario)
        self.agregar(self.concentrado, 1)

        datos = {
            **self.DATOS_ENTREGA,
            "direccion_entrega": "A" * 201,
        }

        respuesta = self.client.post(
            reverse("confirmar_pedido"),
            datos,
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "La dirección no puede superar los 200 caracteres.",
        )
        self.assertEqual(Pedido.objects.count(), 0)

    def test_notas_demasiado_largas_no_crean_pedido(self):
        self.client.force_login(self.usuario)
        self.agregar(self.concentrado, 1)

        datos = {
            **self.DATOS_ENTREGA,
            "notas": "A" * 201,
        }

        respuesta = self.client.post(
            reverse("confirmar_pedido"),
            datos,
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Las notas no pueden superar los 200 caracteres.",
        )
        self.assertEqual(Pedido.objects.count(), 0)

    def test_si_el_stock_cambio_no_se_crea_el_pedido(self):
        self.client.force_login(self.usuario)
        self.agregar(self.snack, 2)

        # Simula que otra compra redujo el inventario.
        self.snack.stock = 1
        self.snack.save()

        respuesta = self.client.post(
            reverse("confirmar_pedido"),
            self.DATOS_ENTREGA,
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Solo quedan 1 unidad(es)",
        )
        self.assertEqual(Pedido.objects.count(), 0)

        self.snack.refresh_from_db()
        self.assertEqual(self.snack.stock, 1)

        # El carrito no se vacía cuando la compra falla.
        self.assertEqual(
            self.client.session["carrito"],
            {str(self.snack.id): 2},
        )

    def test_cliente_no_puede_ver_pedido_de_otro(self):
        pedido = self.crear_pedido(self.usuario)

        self.client.force_login(self.otro_usuario)

        respuesta = self.client.get(
            reverse("detalle_pedido", args=[pedido.id])
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_cliente_puede_ver_su_propio_pedido(self):
        pedido = self.crear_pedido(self.usuario)

        self.client.force_login(self.usuario)

        respuesta = self.client.get(
            reverse("detalle_pedido", args=[pedido.id])
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            respuesta.context["pedido"].id,
            pedido.id,
        )

    def test_mis_pedidos_muestra_solo_los_del_usuario(self):
        pedido_propio = self.crear_pedido(self.usuario)
        pedido_ajeno = self.crear_pedido(self.otro_usuario)

        self.client.force_login(self.usuario)

        respuesta = self.client.get(
            reverse("mis_pedidos")
        )

        self.assertEqual(respuesta.status_code, 200)

        ids_mostrados = list(
            respuesta.context["pedidos"].values_list(
                "id",
                flat=True,
            )
        )

        self.assertIn(pedido_propio.id, ids_mostrados)
        self.assertNotIn(pedido_ajeno.id, ids_mostrados)
