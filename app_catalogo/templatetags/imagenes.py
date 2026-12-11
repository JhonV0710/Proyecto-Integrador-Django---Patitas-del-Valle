from django import template
from django.templatetags.static import static
from django.utils.text import slugify

register = template.Library()


@register.simple_tag
def imagen_de(objeto, carpeta):
    """Devuelve la imagen subida o la imagen estática asociada al nombre."""

    if carpeta not in {"productos", "servicios"}:
        raise ValueError("La carpeta debe ser 'productos' o 'servicios'.")

    imagen_cargada = getattr(objeto, "imagen", None)

    if imagen_cargada:
        try:
            return imagen_cargada.url
        except (AttributeError, ValueError, OSError):
            pass

    nombre = slugify(getattr(objeto, "nombre", ""))

    if not nombre:
        return static("img/logo-patitas.png")

    return static(f"img/{carpeta}/{nombre}.webp")
