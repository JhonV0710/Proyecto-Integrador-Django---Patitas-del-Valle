
"""
Revisión previa al despliegue de Patitas del Valle.

Comprueba archivos, dependencias, configuración de Django,
seguridad básica y migraciones antes de publicar en Render.

Uso:
    python revisar_despliegue.py

Genera:
    revision_despliegue.csv
"""

import csv
import glob
import os
import re
import subprocess
import sys


CARPETA = os.path.dirname(os.path.abspath(__file__))
resultados = []


def anotar(revision, estado, que_hacer=""):
    """Registra una comprobación y su resultado."""

    resultados.append((revision, estado, que_hacer))


def leer(nombre):
    """Lee un archivo en modo binario o devuelve None si no existe."""

    ruta = os.path.join(CARPETA, nombre)

    if not os.path.exists(ruta):
        return None

    with open(ruta, "rb") as archivo:
        return archivo.read()


def ejecutar_comando(comando, entorno, timeout=120):
    """Ejecuta un comando desde la raíz del proyecto."""

    return subprocess.run(
        comando,
        cwd=CARPETA,
        env=entorno,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


# ==========================================================
# 1. CARPETA DEL PROYECTO
# ==========================================================

if os.path.exists(os.path.join(CARPETA, "manage.py")):
    anotar(
        "Carpeta correcta (existe manage.py)",
        "OK",
    )
else:
    anotar(
        "Carpeta correcta (existe manage.py)",
        "FALTA",
        "Coloque este archivo junto a manage.py.",
    )


# ==========================================================
# 2. REQUIREMENTS.TXT
# ==========================================================

datos = leer("requirements.txt")

if datos is None:
    anotar(
        "Archivo requirements.txt",
        "FALTA",
        "Genere el archivo desde el entorno virtual.",
    )
else:
    try:
        if datos.startswith((b"\xff\xfe", b"\xfe\xff")):
            raise UnicodeDecodeError(
                "utf-16",
                b"",
                0,
                1,
                "El archivo parece estar en UTF-16.",
            )

        texto = (
            datos.decode("utf-8-sig")
            .lower()
            .replace("_", "-")
        )

        anotar(
            "requirements.txt se lee como UTF-8",
            "OK",
        )

        paquetes = (
            "django",
            "gunicorn",
            "whitenoise",
            "dj-database-url",
            "psycopg",
        )

        for paquete in paquetes:

            if paquete in texto:
                anotar(
                    f"requirements.txt incluye {paquete}",
                    "OK",
                )
            else:
                anotar(
                    f"requirements.txt incluye {paquete}",
                    "FALTA",
                    (
                        f"Instale {paquete} en el entorno "
                        "y regenere requirements.txt."
                    ),
                )

        # Pillow es necesario porque el catálogo utiliza ImageField.
        if "pillow" in texto:
            anotar(
                "requirements.txt incluye Pillow para imágenes",
                "OK",
            )
        else:
            anotar(
                "requirements.txt incluye Pillow para imágenes",
                "FALTA",
                "Instale Pillow y regenere requirements.txt.",
            )

        # python-dotenv lo utiliza settings.py.
        if "python-dotenv" in texto:
            anotar(
                "requirements.txt incluye python-dotenv",
                "OK",
            )
        else:
            anotar(
                "requirements.txt incluye python-dotenv",
                "FALTA",
                (
                    "Instale python-dotenv y regenere "
                    "requirements.txt."
                ),
            )

    except UnicodeDecodeError:
        anotar(
            "requirements.txt se lee como UTF-8",
            "FALTA",
            (
                "En PowerShell use: "
                "python -m pip freeze | "
                "Out-File -Encoding utf8 requirements.txt"
            ),
        )


# ==========================================================
# 3. BUILD.SH
# ==========================================================

datos = leer("build.sh")

if datos is None:
    anotar(
        "Archivo build.sh",
        "FALTA",
        "Créelo junto a manage.py siguiendo el cuaderno 11.",
    )
else:
    lineas = datos.splitlines()

    primera = (
        lineas[0].decode("utf-8", "ignore")
        if lineas
        else ""
    )

    if primera == "#!/usr/bin/env bash":
        anotar(
            "build.sh tiene la primera línea correcta",
            "OK",
        )
    else:
        anotar(
            "build.sh tiene la primera línea correcta",
            "FALTA",
            f"Primera línea actual: {primera!r}",
        )

    if b"\r" in datos:
        anotar(
            "build.sh utiliza saltos de línea LF",
            "FALTA",
            (
                "Abra build.sh en VS Code, cambie CRLF por LF "
                "y guarde."
            ),
        )
    else:
        anotar(
            "build.sh utiliza saltos de línea LF",
            "OK",
        )

    for orden in (b"collectstatic", b"migrate"):

        if orden in datos:
            anotar(
                f"build.sh ejecuta {orden.decode()}",
                "OK",
            )
        else:
            anotar(
                f"build.sh ejecuta {orden.decode()}",
                "FALTA",
                "Agregue el comando al script.",
            )


# ==========================================================
# 4. VERSIÓN DE PYTHON
# ==========================================================

if leer(".python-version") is None:
    anotar(
        "Archivo .python-version",
        "ALERTA",
        "Créelo con la versión principal, por ejemplo 3.13.",
    )
else:
    anotar(
        "Archivo .python-version",
        "OK",
    )


# ==========================================================
# 5. GITIGNORE
# ==========================================================

datos = leer(".gitignore")

if datos is None:
    anotar(
        "Archivo .gitignore",
        "FALTA",
        "Créelo para evitar subir archivos sensibles.",
    )
else:
    texto = datos.decode("utf-8-sig", "ignore")

    reglas = [
        ("db.sqlite3", "la base de datos local"),
        (".env", "las variables sensibles"),
        ("venv", "el entorno virtual"),
        ("__pycache__", "los archivos temporales"),
        ("staticfiles", "los archivos estáticos generados"),
    ]

    for patron, motivo in reglas:

        if patron in texto:
            anotar(
                f".gitignore excluye {patron}",
                "OK",
            )
        else:
            anotar(
                f".gitignore excluye {patron}",
                "ALERTA",
                f"Agregue {patron} para no subir {motivo}.",
            )


# ==========================================================
# 6. SETTINGS.PY
# ==========================================================

rutas = glob.glob(
    os.path.join(CARPETA, "*", "settings.py")
)

if not rutas:
    anotar(
        "settings.py encontrado",
        "FALTA",
        "No se encontró la carpeta del proyecto Django.",
    )
else:
    with open(rutas[0], encoding="utf-8") as archivo:
        texto = archivo.read()

    # Aceptamos os.environ.get() y os.getenv(), ya que ambos
    # permiten obtener una variable de entorno.
    comprobaciones = [
        (
            r'os\.(?:environ\.get|getenv)\(\s*["\']SECRET_KEY["\']',
            "SECRET_KEY se lee del entorno",
            True,
        ),
        (
            "WhiteNoiseMiddleware",
            "WhiteNoise está configurado en MIDDLEWARE",
            False,
        ),
        (
            "dj_database_url",
            "La base de datos admite DATABASE_URL",
            False,
        ),
        (
            "RENDER_EXTERNAL_HOSTNAME",
            "Se contempla el dominio de Render",
            False,
        ),
        (
            "CSRF_TRUSTED_ORIGINS",
            "CSRF_TRUSTED_ORIGINS está configurado",
            False,
        ),
    ]

    for patron, nombre, es_regex in comprobaciones:

        encontrado = (
            re.search(patron, texto)
            if es_regex
            else re.search(re.escape(patron), texto)
        )

        if encontrado:
            anotar(nombre, "OK")
        else:
            anotar(
                nombre,
                "FALTA",
                "Revise la configuración de settings.py.",
            )

    if "STATICFILES_STORAGE" in texto:
        anotar(
            "Se utiliza STORAGES en lugar de STATICFILES_STORAGE",
            "FALTA",
            (
                "Use STORAGES, como indica el cuaderno "
                "para Django 5.2."
            ),
        )
    else:
        anotar(
            "No se utiliza STATICFILES_STORAGE obsoleto",
            "OK",
        )


# ==========================================================
# 7. ARCHIVOS SENSIBLES SEGUIDOS POR GIT
# ==========================================================

try:
    seguidos = subprocess.run(
        ["git", "ls-files"],
        cwd=CARPETA,
        capture_output=True,
        text=True,
        timeout=20,
    )

    if seguidos.returncode == 0:

        peligrosos = [
            archivo
            for archivo in seguidos.stdout.splitlines()
            if archivo.endswith(("db.sqlite3", ".env"))
        ]

        if peligrosos:
            anotar(
                "Git no sigue secretos ni la base local",
                "FALTA",
                (
                    "Archivos detectados: "
                    + ", ".join(peligrosos)
                    + ". Revise git ls-files y retire "
                    "los archivos del índice si corresponde."
                ),
            )
        else:
            anotar(
                "Git no sigue secretos ni la base local",
                "OK",
            )
    else:
        anotar(
            "Repositorio Git disponible",
            "ALERTA",
            "Compruebe que Git esté iniciado.",
        )

except (OSError, subprocess.SubprocessError):
    anotar(
        "Repositorio Git disponible",
        "ALERTA",
        "No se pudo ejecutar git en este equipo.",
    )


# ==========================================================
# 8. SIMULACRO DE SERVIDOR
# ==========================================================

entorno = dict(
    os.environ,
    DEBUG="False",
    SECRET_KEY=(
        "clave-temporal-exclusiva-para-revision-"
        + "x" * 40
    ),
    RENDER_EXTERNAL_HOSTNAME="prueba.onrender.com",
    PYTHONDONTWRITEBYTECODE="1",
)

if os.path.exists(os.path.join(CARPETA, "manage.py")):

    try:
        resultado = ejecutar_comando(
            [
                sys.executable,
                "manage.py",
                "check",
                "--deploy",
            ],
            entorno,
        )

        salida = resultado.stdout + resultado.stderr

        if resultado.returncode != 0:
            ultimas_lineas = salida.strip().splitlines()

            detalle = (
                ultimas_lineas[-1][:200]
                if ultimas_lineas
                else "No se obtuvo información del error."
            )

            anotar(
                "Simulacro de servidor (check --deploy)",
                "FALTA",
                detalle,
            )
        else:
            avisos = salida.count("(security.W")

            if avisos:
                anotar(
                    "Simulacro de servidor (check --deploy)",
                    "ALERTA",
                    (
                        f"Django informó {avisos} aviso(s) "
                        "de seguridad. Revise la salida completa "
                        "y decida cuáles deben corregirse."
                    ),
                )
            else:
                anotar(
                    "Simulacro de servidor (check --deploy)",
                    "OK",
                )

    except (OSError, subprocess.SubprocessError) as error:
        anotar(
            "Simulacro de servidor (check --deploy)",
            "FALTA",
            f"No se pudo ejecutar el control: {error}",
        )

    try:
        resultado = ejecutar_comando(
            [
                sys.executable,
                "manage.py",
                "makemigrations",
                "--check",
                "--dry-run",
            ],
            entorno,
        )

        if resultado.returncode == 0:
            anotar(
                "No hay migraciones pendientes de crear",
                "OK",
            )
        else:
            anotar(
                "No hay migraciones pendientes de crear",
                "FALTA",
                (
                    "Revise los modelos y ejecute "
                    "python manage.py makemigrations."
                ),
            )

    except (OSError, subprocess.SubprocessError) as error:
        anotar(
            "Comprobación de migraciones",
            "FALTA",
            f"No se pudo comprobar: {error}",
        )


# ==========================================================
# 9. MOSTRAR RESULTADOS Y GENERAR CSV
# ==========================================================

iconos = {
    "OK": "✅",
    "ALERTA": "⚠️",
    "FALTA": "❌",
}

print("\nREVISIÓN PREVIA AL DESPLIEGUE\n")

for revision, estado, que_hacer in resultados:

    linea = f"{iconos[estado]} {estado:<6} {revision}"
    print(linea)

    if que_hacer and estado != "OK":
        print(f"           -> {que_hacer}")


total_falta = sum(
    1
    for resultado in resultados
    if resultado[1] == "FALTA"
)

total_alerta = sum(
    1
    for resultado in resultados
    if resultado[1] == "ALERTA"
)

total_ok = sum(
    1
    for resultado in resultados
    if resultado[1] == "OK"
)

print(
    f"\nResumen: {len(resultados)} revisiones"
    f" | {total_ok} OK"
    f" | {total_alerta} ALERTA"
    f" | {total_falta} FALTA"
)

ruta_csv = os.path.join(
    CARPETA,
    "revision_despliegue.csv",
)

with open(
    ruta_csv,
    "w",
    newline="",
    encoding="utf-8-sig",
) as archivo:

    escritor = csv.writer(
        archivo,
        delimiter=";",
    )

    escritor.writerow(
        ["Revisión", "Resultado", "Qué hacer"]
    )

    escritor.writerows(resultados)

print("\nInforme guardado en revision_despliegue.csv")

sys.exit(1 if total_falta else 0)
