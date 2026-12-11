from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app_usuarios.permisos import (
    ROL_CLIENTE,
    crear_roles,
)

from .models import Categoria, Producto, Servicio


Usuario = get_user_model()


class CatalogoTests(TestCase):
    """Comprueba el listado, los filtros y los detalles del catálogo."""

    def setUp(self):
        self.alimentos = Categoria.objects.create(
            nombre="Alimento",
            descripcion="Alimentos para mascotas",
        )

        self.juguetes = Categoria.objects.create(
            nombre="Juguetes",
            descripcion="Juguetes para mascotas",
        )

        self.concentrado = Producto.objects.create(
            nombre="Concentrado adulto",
            descripcion="Alimento para perros adultos",
            precio=100000,
            stock=10,
            categoria=self.alimentos,
        )

        self.pelota = Producto.objects.create(
            nombre="Pelota de caucho",
            descripcion="Juguete resistente",
            precio=15000,
            stock=5,
            categoria=self.juguetes,
        )

        self.producto_oculto = Producto.objects.create(
            nombre="Producto oculto",
            descripcion="Producto no disponible",
            precio=9000,
            stock=5,
            categoria=self.juguetes,
            disponible=False,
        )

    def test_lista_muestra_solo_productos_disponibles(self):
        respuesta = self.client.get(
            reverse("lista_productos")
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Concentrado adulto")
        self.assertContains(respuesta, "Pelota de caucho")
        self.assertNotContains(respuesta, "Producto oculto")

    def test_filtro_por_categoria(self):
        respuesta = self.client.get(
            reverse("lista_productos"),
            {"categoria": self.juguetes.id},
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Pelota de caucho")
        self.assertNotContains(respuesta, "Concentrado adulto")

    def test_busqueda_por_nombre(self):
        respuesta = self.client.get(
            reverse("lista_productos"),
            {"q": "concentr"},
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Concentrado adulto")
        self.assertNotContains(respuesta, "Pelota de caucho")

    def test_busqueda_y_categoria_se_pueden_combinar(self):
        respuesta = self.client.get(
            reverse("lista_productos"),
            {
                "categoria": self.alimentos.id,
                "q": "adulto",
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Concentrado adulto")
        self.assertNotContains(respuesta, "Pelota de caucho")

    def test_categoria_invalida_no_produce_error(self):
        respuesta = self.client.get(
            reverse("lista_productos"),
            {"categoria": "texto-no-numerico"},
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Concentrado adulto")
        self.assertContains(respuesta, "Pelota de caucho")

    def test_detalle_de_producto_existente(self):
        respuesta = self.client.get(
            reverse(
                "detalle_producto",
                args=[self.concentrado.id],
            )
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Concentrado adulto")

    def test_detalle_de_producto_inexistente_da_404(self):
        respuesta = self.client.get(
            reverse("detalle_producto", args=[9999])
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_detalle_de_producto_no_disponible_da_404(self):
        respuesta = self.client.get(
            reverse(
                "detalle_producto",
                args=[self.producto_oculto.id],
            )
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_lista_de_servicios_muestra_solo_los_activos(self):
        Servicio.objects.create(
            nombre="Baño y corte",
            tipo="PELUQUERIA",
            precio=65000,
            duracion_minutos=90,
            activo=True,
        )

        Servicio.objects.create(
            nombre="Servicio suspendido",
            tipo="VETERINARIA",
            precio=50000,
            duracion_minutos=30,
            activo=False,
        )

        respuesta = self.client.get(
            reverse("lista_servicios")
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Baño y corte")
        self.assertNotContains(respuesta, "Servicio suspendido")


class InicializarTests(TestCase):
    """Comprueba la carga de datos iniciales y sus permisos."""

    def setUp(self):
        crear_roles()

        self.administrador = Usuario.objects.create_superuser(
            username="administrador",
            email="admin@correo.example",
            password="ClaveSegura#2026",
        )

        self.cliente = Usuario.objects.create_user(
            username="cliente",
            email="cliente@correo.example",
            password="ClaveSegura#2026",
        )

        self.rol_cliente = crear_roles()[0]
        self.cliente.groups.add(self.rol_cliente)

        self.url = reverse("inicializar")

    def test_administrador_puede_cargar_datos(self):
        self.client.force_login(self.administrador)

        respuesta = self.client.post(self.url)

        self.assertRedirects(
            respuesta,
            reverse("lista_productos"),
        )

        self.assertEqual(Categoria.objects.count(), 4)
        self.assertEqual(Producto.objects.count(), 12)
        self.assertEqual(Servicio.objects.count(), 5)

    def test_cargar_datos_dos_veces_no_duplica_registros(self):
        self.client.force_login(self.administrador)

        self.client.post(self.url)
        self.client.post(self.url)

        self.assertEqual(Categoria.objects.count(), 4)
        self.assertEqual(Producto.objects.count(), 12)
        self.assertEqual(Servicio.objects.count(), 5)

    def test_visitante_anonimo_es_enviado_al_login(self):
        respuesta = self.client.post(self.url)

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("login"), respuesta.url)

    def test_cliente_no_puede_inicializar_datos(self):
        self.client.force_login(self.cliente)

        respuesta = self.client.post(self.url)

        self.assertRedirects(
            respuesta,
            reverse("inicio"),
        )

        self.assertEqual(Categoria.objects.count(), 0)
        self.assertEqual(Producto.objects.count(), 0)
        self.assertEqual(Servicio.objects.count(), 0)

    def test_inicializar_solo_acepta_post(self):
        self.client.force_login(self.administrador)

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 405)
        self.assertEqual(Categoria.objects.count(), 0)
