from django.db import migrations


def copiar_precios_servicios(apps, schema_editor):
    """Copia el precio actual del servicio a las citas existentes."""

    Cita = apps.get_model("app_agenda", "Cita")

    base_datos = schema_editor.connection.alias

    citas = (
        Cita.objects.using(base_datos)
        .select_related("servicio")
        .all()
    )

    for cita in citas.iterator():
        Cita.objects.using(base_datos).filter(
            pk=cita.pk
        ).update(
            precio_servicio=cita.servicio.precio
        )


class Migration(migrations.Migration):

    dependencies = [
        (
            "app_agenda",
            "0002_cita_precio_servicio_cita_cita_precio_no_negativo",
        ),
        (
            "app_catalogo",
            "0002_alter_producto_precio_alter_servicio_precio_and_more",
        ),
    ]

    operations = [
        migrations.RunPython(
            copiar_precios_servicios,
            migrations.RunPython.noop,
        ),
    ]
