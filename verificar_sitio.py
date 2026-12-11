"""
Verifica las principales rutas del sitio Patitas del Valle
publicado en Render y genera verificacion_sitio.csv.

Uso:
    python verificar_sitio.py https://tu-sitio.onrender.com
"""

import csv
import sys
import time
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
)


class SinRedireccion(HTTPRedirectHandler):
    """Evita seguir redirecciones para comprobar su código HTTP."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class BuscadorCSS(HTMLParser):
    """Extrae enlaces CSS locales utilizados por la página."""

    def __init__(self):
        super().__init__()
        self.enlaces = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "link":
            return

        atributos = dict(attrs)
        rel = atributos.get("rel", "").lower().split()
        href = atributos.get("href", "")

        if "stylesheet" not in rel or not href:
            return

        ruta = urlsplit(href).path

        if (
            ruta.startswith("/static/")
            or ruta.startswith("static/")
        ):
            if ruta.lower().endswith(".css"):
                self.enlaces.append(href)


def consultar(url, abridor):
    """Devuelve código HTTP, contenido y posible error."""

    solicitud = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 PatitasDelValle-Verifier"
        },
    )

    try:
        with abridor.open(solicitud, timeout=120) as respuesta:
            return respuesta.status, respuesta.read(), None

    except HTTPError as error:
        return error.code, error.read(), None

    except (URLError, TimeoutError) as error:
        return None, b"", str(error)


def registrar_resultado(filas, ruta, descripcion, esperado, codigo,
                        inicio, error=None):
    segundos = round(time.time() - inicio, 2)

    estado = "PASÓ" if codigo == esperado else "FALLÓ"

    obtenido = codigo if codigo is not None else f"Sin respuesta: {error}"

    filas.append([
        ruta,
        descripcion,
        esperado,
        obtenido,
        segundos,
        estado,
    ])

    print(
        f"{estado:<6} {ruta:<40} "
        f"esperado {esperado} "
        f"obtenido {obtenido!s:<25} "
        f"{segundos:>6} s   {descripcion}"
    )


def main():
    if len(sys.argv) != 2:
        print(
            "Uso: python verificar_sitio.py "
            "https://tu-sitio.onrender.com"
        )
        sys.exit(2)

    base = sys.argv[1].rstrip("/")
    partes = urlsplit(base)

    if partes.scheme not in ("http", "https") or not partes.netloc:
        print("Error: proporciona una URL válida del sitio.")
        sys.exit(2)

    abridor = build_opener(SinRedireccion())
    filas = []

    print("\nVERIFICACIÓN DE PATITAS DEL VALLE\n")

    # 1. Página principal
    inicio = time.time()
    codigo, contenido, error = consultar(base + "/", abridor)

    registrar_resultado(
        filas,
        "/",
        "Página de inicio",
        200,
        codigo,
        inicio,
        error,
    )

    # 2. Encontrar el CSS real generado por WhiteNoise.
    analizador = BuscadorCSS()
    analizador.feed(contenido.decode("utf-8", errors="replace"))

    enlaces = analizador.enlaces

    # Preferir la hoja de estilos principal del proyecto.
    enlaces_styles = [
        enlace
        for enlace in enlaces
        if "styles" in urlsplit(enlace).path.lower()
    ]

    if enlaces_styles:
        enlace_css = enlaces_styles[0]
    elif enlaces:
        enlace_css = enlaces[0]
    else:
        enlace_css = None

    # 3. Catálogo
    pruebas = [
        (
            "/catalogo/",
            200,
            "Catálogo de productos",
        ),
        (
            "/catalogo/servicios/",
            200,
            "Lista de servicios",
        ),
        (
            "/usuarios/login/",
            200,
            "Formulario de ingreso",
        ),
        (
            "/admin/login/",
            200,
            "Ingreso al panel de administración",
        ),
        (
            "/tienda/mis-pedidos/",
            302,
            "Pedidos sin sesión: redirección al ingreso",
        ),
        (
            "/esta-ruta-no-existe/",
            404,
            "Página 404 propia",
        ),
    ]

    for ruta, esperado, descripcion in pruebas:
        inicio = time.time()
        codigo, _, error = consultar(base + ruta, abridor)

        registrar_resultado(
            filas,
            ruta,
            descripcion,
            esperado,
            codigo,
            inicio,
            error,
        )

    # 4. Comprobar la hoja CSS real.
    if enlace_css:
        url_css = urljoin(base + "/", enlace_css)
        ruta_css = urlsplit(url_css).path

        inicio = time.time()
        codigo, _, error = consultar(url_css, abridor)

        registrar_resultado(
            filas,
            ruta_css,
            "Archivo CSS principal servido por WhiteNoise",
            200,
            codigo,
            inicio,
            error,
        )
    else:
        registrar_resultado(
            filas,
            "CSS no encontrado en la página principal",
            "Hoja de estilos de WhiteNoise",
            200,
            None,
            time.time(),
            "No se encontró un enlace CSS local en la portada.",
        )

    # Guardar evidencia CSV.
    with open(
        "verificacion_sitio.csv",
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as archivo:

        escritor = csv.writer(archivo, delimiter=";")

        escritor.writerow([
            "Dirección",
            "Qué se comprueba",
            "Código esperado",
            "Código obtenido",
            "Segundos",
            "Estado",
        ])

        escritor.writerows(filas)

    fallaron = sum(
        1 for fila in filas if fila[-1] == "FALLÓ"
    )

    pasaron = len(filas) - fallaron

    print(
        f"\n{len(filas)} comprobaciones: "
        f"{pasaron} pasaron, {fallaron} fallaron."
    )

    print("Informe guardado en verificacion_sitio.csv")

    sys.exit(1 if fallaron else 0)


if __name__ == "__main__":
    main()
