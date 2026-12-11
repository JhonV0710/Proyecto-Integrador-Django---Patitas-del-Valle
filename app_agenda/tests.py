from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota

from .models import Cita


Usuario = get_user_model()


def proxima_fecha(dia_semana, hora=10, minuto=0):
    """
    Calcula una fecha futura para el día de la semana solicitado.

    Lunes = 0 ... Domingo = 6.
    Se deja un margen mínimo de dos días para evitar
    que las pruebas fallen por la anticipación mínima.
    """
    hoy = timezone.localdate()

    dias = (dia_semana - hoy.weekday()) % 7

    if dias < 2:
        dias += 7

    fecha = hoy + timedelta(days=dias)

    fecha_texto = fecha.strftime("%Y-%m-%d")
    hora_texto = f"{hora:02d}:{minuto:02d}"

    return fecha_texto, hora_texto


class AgendaTests(TestCase):
    """Comprueba las reglas de solicitud y cancelación de citas."""

    def setUp(self):
        self.servicio = Servicio.objects.create(
            nombre="Baño y corte",
            tipo="PELUQUERIA",
            descripcion="Baño y corte para mascotas",
            precio=65000,
            duracion_minutos=90,
            activo=True,
        )

        self.usuario = Usuario.objects.create_user(
            username="marta",
            email="marta@correo.example",
            password="ClaveSegura#2026",
        )

        self.otro_usuario = Usuario.objects.create_user(
            username="jorge",
            email="jorge@correo.example",
            password="ClaveSegura#2026",
        )

        self.mascota = Mascota.objects.create(
            propietario=self.usuario,
            nombre="Rocky",
            especie="PERRO",
        )

        self.url = reverse(
            "agendar",
            args=[self.servicio.id],
        )

    def solicitar(
        self,
        fecha=None,
        hora="10:00",
        mascota=None,
        observaciones="",
    ):
        """Envía el formulario de solicitud de una cita."""

        if fecha is None:
            fecha, _ = proxima_fecha(dia_semana=1)

        if mascota is None:
            mascota = self.mascota

        return self.client.post(
            self.url,
            {
                "mascota": mascota.id if mascota else "",
                "fecha": fecha,
                "hora": hora,
                "observaciones": observaciones,
            },
        )

    def crear_cita(
        self,
        cliente,
        mascota,
        fecha,
        hora="10:00",
        estado="SOLICITADA",
        servicio=None,
    ):
        """Crea una cita directamente para preparar una prueba."""

        fecha_naive = datetime.strptime(
            f"{fecha}T{hora}",
            "%Y-%m-%dT%H:%M",
        )

        fecha_hora = timezone.make_aware(
            fecha_naive,
            timezone.get_current_timezone(),
        )

        return Cita.objects.create(
            cliente=cliente,
            mascota=mascota,
            servicio=servicio or self.servicio,
            fecha_hora=fecha_hora,
            estado=estado,
        )

    def test_agendar_exige_iniciar_sesion(self):
        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("login"), respuesta.url)

    def test_sin_mascotas_se_envia_a_registrar_una(self):
        self.client.force_login(self.otro_usuario)

        respuesta = self.client.get(self.url)

        self.assertRedirects(
            respuesta,
            reverse("nueva_mascota"),
        )

        self.assertEqual(Cita.objects.count(), 0)

    def test_cita_valida_queda_solicitada(self):
        self.client.force_login(self.usuario)

        fecha, hora = proxima_fecha(dia_semana=1)

        respuesta = self.solicitar(
            fecha=fecha,
            hora=hora,
        )

        self.assertRedirects(
            respuesta,
            reverse("mis_citas"),
        )

        cita = Cita.objects.get()

        self.assertEqual(cita.estado, "SOLICITADA")
        self.assertEqual(cita.cliente, self.usuario)
        self.assertEqual(cita.mascota, self.mascota)
        self.assertEqual(cita.servicio, self.servicio)
        self.assertEqual(cita.fecha_hora.weekday(), 1)
        self.assertEqual(timezone.localtime(cita.fecha_hora).hour,10,)

    def test_domingo_es_rechazado(self):
        self.client.force_login(self.usuario)

        fecha, hora = proxima_fecha(dia_semana=6)

        respuesta = self.solicitar(
            fecha=fecha,
            hora=hora,
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "No atendemos los domingos.",
        )
        self.assertEqual(Cita.objects.count(), 0)

    def test_fuera_de_horario_es_rechazado(self):
        self.client.force_login(self.usuario)

        fecha, _ = proxima_fecha(dia_semana=1)

        respuesta = self.solicitar(
            fecha=fecha,
            hora="19:00",
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "El horario de atención es de 8:00 a. m. a 5:00 p. m.",
        )
        self.assertEqual(Cita.objects.count(), 0)

    def test_hora_de_cierre_no_se_puede_reservar(self):
        self.client.force_login(self.usuario)

        fecha, _ = proxima_fecha(dia_semana=1)

        respuesta = self.solicitar(
            fecha=fecha,
            hora="17:00",
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "El horario de atención es de 8:00 a. m. a 5:00 p. m.",
        )
        self.assertEqual(Cita.objects.count(), 0)

    def test_minutos_distintos_de_cero_o_treinta_son_rechazados(self):
        self.client.force_login(self.usuario)

        fecha, _ = proxima_fecha(dia_semana=1)

        respuesta = self.solicitar(
            fecha=fecha,
            hora="10:15",
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Las citas se programan en punto o y media",
        )
        self.assertEqual(Cita.objects.count(), 0)

    def test_fecha_pasada_es_rechazada(self):
        self.client.force_login(self.usuario)

        ayer = timezone.localdate() - timedelta(days=1)

        respuesta = self.solicitar(
            fecha=ayer.strftime("%Y-%m-%d"),
            hora="10:00",
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "La cita debe programarse con al menos una hora de anticipación.",
        )
        self.assertEqual(Cita.objects.count(), 0)

    def test_fecha_con_formato_invalido_es_rechazada(self):
        self.client.force_login(self.usuario)

        respuesta = self.solicitar(
            fecha="mañana-no-es-una-fecha",
            hora="10:00",
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Indique una fecha y hora válidas.",
        )
        self.assertEqual(Cita.objects.count(), 0)

    def test_no_se_puede_agendar_con_mascota_de_otro_cliente(self):
        mascota_ajena = Mascota.objects.create(
            propietario=self.otro_usuario,
            nombre="Luna",
            especie="GATO",
        )

        self.client.force_login(self.usuario)

        fecha, hora = proxima_fecha(dia_semana=1)

        respuesta = self.solicitar(
            fecha=fecha,
            hora=hora,
            mascota=mascota_ajena,
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Seleccione una de sus mascotas.",
        )
        self.assertEqual(Cita.objects.count(), 0)

    def test_mismo_horario_no_se_puede_reservar_dos_veces(self):
        fecha, hora = proxima_fecha(dia_semana=2)

        self.client.force_login(self.usuario)

        primera_respuesta = self.solicitar(
            fecha=fecha,
            hora=hora,
        )

        self.assertRedirects(
            primera_respuesta,
            reverse("mis_citas"),
        )
        self.assertEqual(Cita.objects.count(), 1)

        otra_mascota = Mascota.objects.create(
            propietario=self.otro_usuario,
            nombre="Luna",
            especie="GATO",
        )

        self.client.force_login(self.otro_usuario)

        segunda_respuesta = self.solicitar(
            fecha=fecha,
            hora=hora,
            mascota=otra_mascota,
        )

        self.assertEqual(segunda_respuesta.status_code, 200)
        self.assertContains(
            segunda_respuesta,
            "Ese horario ya está reservado para este servicio.",
        )
        self.assertEqual(Cita.objects.count(), 1)

    def test_horario_cancelado_vuelve_a_quedar_disponible(self):
        fecha, hora = proxima_fecha(dia_semana=3)

        self.client.force_login(self.usuario)

        self.solicitar(
            fecha=fecha,
            hora=hora,
        )

        cita = Cita.objects.get()

        respuesta_cancelacion = self.client.post(
            reverse("cancelar_cita", args=[cita.id])
        )

        self.assertRedirects(
            respuesta_cancelacion,
            reverse("mis_citas"),
        )

        cita.refresh_from_db()
        self.assertEqual(cita.estado, "CANCELADA")

        otra_mascota = Mascota.objects.create(
            propietario=self.otro_usuario,
            nombre="Luna",
            especie="GATO",
        )

        self.client.force_login(self.otro_usuario)

        respuesta_nueva_cita = self.solicitar(
            fecha=fecha,
            hora=hora,
            mascota=otra_mascota,
        )

        self.assertRedirects(
            respuesta_nueva_cita,
            reverse("mis_citas"),
        )

        self.assertEqual(Cita.objects.count(), 2)
        self.assertEqual(
            Cita.objects.filter(estado="CANCELADA").count(),
            1,
        )
        self.assertEqual(
            Cita.objects.filter(estado="SOLICITADA").count(),
            1,
        )

    def test_mismo_horario_puede_usarse_para_otro_servicio(self):
        fecha, hora = proxima_fecha(dia_semana=2)

        self.client.force_login(self.usuario)

        self.solicitar(
            fecha=fecha,
            hora=hora,
        )

        otro_servicio = Servicio.objects.create(
            nombre="Consulta veterinaria",
            tipo="VETERINARIA",
            precio=70000,
            duracion_minutos=30,
            activo=True,
        )

        url_otro_servicio = reverse(
            "agendar",
            args=[otro_servicio.id],
        )

        respuesta = self.client.post(
            url_otro_servicio,
            {
                "mascota": self.mascota.id,
                "fecha": fecha,
                "hora": hora,
                "observaciones": "",
            },
        )

        self.assertRedirects(
            respuesta,
            reverse("mis_citas"),
        )
        self.assertEqual(Cita.objects.count(), 2)

    def test_mis_citas_muestra_solo_las_del_usuario(self):
        fecha1, _ = proxima_fecha(dia_semana=1)
        fecha2, _ = proxima_fecha(dia_semana=2)

        cita_propia = self.crear_cita(
            cliente=self.usuario,
            mascota=self.mascota,
            fecha=fecha1,
            hora="10:00",
        )

        mascota_ajena = Mascota.objects.create(
            propietario=self.otro_usuario,
            nombre="Luna",
            especie="GATO",
        )

        cita_ajena = self.crear_cita(
            cliente=self.otro_usuario,
            mascota=mascota_ajena,
            fecha=fecha2,
            hora="11:00",
        )

        self.client.force_login(self.usuario)

        respuesta = self.client.get(
            reverse("mis_citas")
        )

        self.assertEqual(respuesta.status_code, 200)

        ids_mostrados = list(
            respuesta.context["citas"].values_list(
                "id",
                flat=True,
            )
        )

        self.assertIn(cita_propia.id, ids_mostrados)
        self.assertNotIn(cita_ajena.id, ids_mostrados)

    def test_mis_citas_exige_iniciar_sesion(self):
        respuesta = self.client.get(
            reverse("mis_citas")
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("login"), respuesta.url)

    def test_cancelar_cita_ajena_da_404(self):
        fecha, _ = proxima_fecha(dia_semana=1)

        cita = self.crear_cita(
            cliente=self.usuario,
            mascota=self.mascota,
            fecha=fecha,
        )

        self.client.force_login(self.otro_usuario)

        respuesta = self.client.post(
            reverse("cancelar_cita", args=[cita.id])
        )

        self.assertEqual(respuesta.status_code, 404)

        cita.refresh_from_db()
        self.assertEqual(cita.estado, "SOLICITADA")

    def test_cliente_puede_cancelar_su_cita(self):
        fecha, hora = proxima_fecha(dia_semana=1)

        self.client.force_login(self.usuario)

        self.solicitar(
            fecha=fecha,
            hora=hora,
        )

        cita = Cita.objects.get()

        respuesta = self.client.post(
            reverse("cancelar_cita", args=[cita.id])
        )

        self.assertRedirects(
            respuesta,
            reverse("mis_citas"),
        )

        cita.refresh_from_db()
        self.assertEqual(cita.estado, "CANCELADA")

    def test_cancelar_cita_solo_acepta_post(self):
        fecha, _ = proxima_fecha(dia_semana=1)

        cita = self.crear_cita(
            cliente=self.usuario,
            mascota=self.mascota,
            fecha=fecha,
        )

        self.client.force_login(self.usuario)

        respuesta = self.client.get(
            reverse("cancelar_cita", args=[cita.id])
        )

        self.assertEqual(respuesta.status_code, 405)

        cita.refresh_from_db()
        self.assertEqual(cita.estado, "SOLICITADA")

    def test_cita_realizada_no_se_puede_cancelar(self):
        fecha, _ = proxima_fecha(dia_semana=1)

        cita = self.crear_cita(
            cliente=self.usuario,
            mascota=self.mascota,
            fecha=fecha,
            estado="REALIZADA",
        )

        self.client.force_login(self.usuario)

        respuesta = self.client.post(
            reverse("cancelar_cita", args=[cita.id])
        )

        self.assertRedirects(
            respuesta,
            reverse("mis_citas"),
        )

        cita.refresh_from_db()
        self.assertEqual(cita.estado, "REALIZADA")

    def test_observaciones_mayores_a_200_caracteres_son_rechazadas(self):
        self.client.force_login(self.usuario)

        fecha, hora = proxima_fecha(dia_semana=1)

        respuesta = self.solicitar(
            fecha=fecha,
            hora=hora,
            observaciones="A" * 201,
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Las observaciones no pueden superar los 200 caracteres.",
        )
        self.assertEqual(Cita.objects.count(), 0)

    def test_no_se_puede_agendar_un_servicio_inactivo(self):
        self.client.force_login(self.usuario)

        self.servicio.activo = False
        self.servicio.save()

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(Cita.objects.count(), 0)
