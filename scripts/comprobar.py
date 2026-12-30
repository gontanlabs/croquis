"""Comprobar el proyecto con UN comando: lo usan el pre-commit, la CI y Claude antes de dar algo por terminado.

    python scripts/comprobar.py            todo (tests, lint, compilación y documentos)
    python scripts/comprobar.py --rapido   solo lo rápido (antes de cada commit)

Detecta solo lo que hay en el repo (package.json, tests de Python, Gradle). Lo propio del proyecto va en PROPIAS.
Sin --rapido pasa también gitleaks por todo el historial, con la misma versión que la CI: lo que la CI rechazaría se
ve antes de subir (2026-11-29: ocho commits del panel en rojo por un falso positivo que aquí no se veía). Y siempre, por
lo preparado con git add: el historial no lo mira hasta después del commit (2026-12-02: Jose, un correo por cada fallo).
Sale con 0 si todo está en verde y con 1 si algo falla.

Este fichero es la plantilla común (herramientas/plantilla/repo/scripts/comprobar.py) y lo pone al día
herramientas/plantilla/actualizar_comprobar.py: lo propio del proyecto va SOLO entre las dos marcas de abajo.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# --- propio del proyecto (actualizar_comprobar.py no toca lo que hay entre estas dos marcas) ---
# Comprobaciones propias del proyecto: (nombre, orden, ¿rápida?). Ejemplo: ("render de muestra", ["python", "x.py"], False)
PROPIAS = [
    ("sin datos de clientes en git", [sys.executable, "scripts/sin_datos_clientes.py"], True),
    ("ruff (errores reales)", [sys.executable, "-m", "ruff", "check", "--quiet", "."], True),
    # El listón de docs/ARRANQUE.md › 3 que cabe en el repo: la vivienda inventada cierra a ±5 mm por estancia, el
    # cuadro de superficies da el área del polígono y la cara de pared no se va a un reflejo.
    ("listón: vivienda a ±5 mm, superficies y reflejos",
     [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
      "tests/test_vivienda.py", "tests/test_cuadro_superficies.py", "tests/test_elegir_cara.py"], True),
]

# Croquis: los tests tardan menos de un segundo, así que también van antes de cada commit.
TESTS_RAPIDOS = True
# --- fin de lo propio del proyecto ---

# gitleaks: la misma versión que el trabajo «secretos» de la CI (.github/workflows/ci.yml), y la huella del zip de
# Windows según el fichero de sumas oficial de esa versión. Se baja una vez por equipo, fuera de los repos.
GITLEAKS_VERSION = "8.30.1"
GITLEAKS_HUELLA = "d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e"

MAX_LINEAS_CLAUDE = 100  # CLAUDE.md: solo lo que no se deduce del código


# Dónde puede estar cada documento (como en herramientas/organizacion/tablero.py): DeCA10 lleva ROADMAP.md en la raíz,
# y DeCA10 y Pequod llevan su diario en docs/SESIONES.md.
DOCUMENTOS = {
    "README.md": ["README.md"],
    "CLAUDE.md": ["CLAUDE.md"],
    "docs/ROADMAP.md": ["docs/ROADMAP.md", "ROADMAP.md"],
    "docs/DECISIONES.md": ["docs/DECISIONES.md"],
    "docs/BITACORA.md": ["docs/BITACORA.md", "docs/SESIONES.md"],
}


def documento(nombre):
    """La ruta del documento en este repo (la primera que exista), o None."""
    return next((RAIZ / r for r in DOCUMENTOS[nombre] if (RAIZ / r).is_file()), None)


def documentos():
    """La plantilla: README, CLAUDE.md corto y los documentos de seguimiento, con «Siguiente paso» escrito."""
    fallos = []
    for nombre in DOCUMENTOS:
        if documento(nombre) is None:
            fallos.append(f"falta {nombre}")
    claude = RAIZ / "CLAUDE.md"
    if claude.is_file():
        n = len(claude.read_text(encoding="utf-8", errors="replace").splitlines())
        if n > MAX_LINEAS_CLAUDE:
            fallos.append(f"CLAUDE.md tiene {n} líneas (máximo {MAX_LINEAS_CLAUDE}: solo lo que no se deduce del código)")
    roadmap = documento("docs/ROADMAP.md")
    if roadmap:
        texto = roadmap.read_text(encoding="utf-8", errors="replace")
        # «## Siguiente paso» o numerada, «## 3. Siguiente paso» (DeCA10), como en tablero.py
        m = re.search(r"^## (?:\d+\.\s*)?Siguiente paso\s*\n(.*?)(?=^## |\Z)", texto, re.M | re.S)
        if not m:
            fallos.append(f"{roadmap.relative_to(RAIZ).as_posix()} no tiene la sección «## Siguiente paso»")
        elif not m.group(1).strip():
            fallos.append("«Siguiente paso» está vacío")
    return fallos


def ejecutar(orden):
    exe = shutil.which(orden[0])
    if not exe:
        return 127, f"no encuentro «{orden[0]}» (¿está instalado?)"
    r = subprocess.run([exe, *orden[1:]], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    salida = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode, "\n".join(salida[-25:])


def py_guardados():
    salida = subprocess.run(["git", "-C", str(RAIZ), "ls-files", "-z", "*.py"], capture_output=True).stdout
    return [RAIZ / p.decode("utf-8", "surrogateescape") for p in salida.split(b"\0") if p]


def compilar():
    """Compila en memoria (sin escribir __pycache__) cada .py guardado que siga en el disco."""
    fallos = 0
    for f in py_guardados():
        if f.is_file():
            try:
                compile(f.read_bytes(), str(f), "exec")
            except (SyntaxError, ValueError) as e:
                fallos += 1
                print(f"{f.relative_to(RAIZ).as_posix()}: {e}")
    return 1 if fallos else 0


def gitleaks_exe():
    """El gitleaks de la versión fijada, bajado y verificado la primera vez (en %LOCALAPPDATA%\\gontanlabs)."""
    carpeta = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "gontanlabs" / "gitleaks" / GITLEAKS_VERSION
    exe = carpeta / "gitleaks.exe"
    if exe.is_file():
        return exe
    url = (f"https://github.com/gitleaks/gitleaks/releases/download/v{GITLEAKS_VERSION}/"
           f"gitleaks_{GITLEAKS_VERSION}_windows_x64.zip")
    with urllib.request.urlopen(url, timeout=120) as r:
        datos = r.read()
    if hashlib.sha256(datos).hexdigest() != GITLEAKS_HUELLA:
        raise RuntimeError("la descarga de gitleaks no coincide con su huella: no se usa")
    carpeta.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        exe.write_bytes(z.read("gitleaks.exe"))
    return exe


def secretos(preparado=False):
    """gitleaks sobre todo el historial, como la CI; con `preparado`, sobre lo que hay en el índice de git (lo que se va a
    guardar). En la CI lo hace su propio trabajo («secretos»)."""
    if os.environ.get("CI"):
        print("aviso: secretos: en la CI los busca su propio trabajo (gitleaks); aquí se salta")
        return 0
    if sys.platform != "win32":
        print("aviso: secretos: gitleaks local solo está preparado para Windows (los equipos de Gontan Labs)")
        return 0
    if not (RAIZ / ".git").exists():
        print("aviso: secretos: no es un repo de git")
        return 0
    try:
        exe = gitleaks_exe()
    except Exception as e:  # noqa: BLE001 — sin red o huella distinta: se dice y queda en rojo
        if preparado:  # antes de cada commit no bloquea por falta de red; la comprobación entera, sí
            print(f"aviso: secretos: no se ha podido preparar gitleaks {GITLEAKS_VERSION}: {e}")
            return 0
        print(f"no se ha podido preparar gitleaks {GITLEAKS_VERSION}: {e}")
        return 1
    modo = ["--pre-commit", "--staged"] if preparado else []
    r = subprocess.run([str(exe), "git", *modo, "--redact", "--verbose", "--no-banner", "--exit-code", "1", "."], cwd=RAIZ,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        limpio = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)
        print(limpio.strip())
        print("(un falso positivo va a .gitleaksignore con su huella y el porqué)")
    return r.returncode


def detectadas(rapido):
    """Las comprobaciones que el propio repo declara, sin inventar ninguna."""
    lista = []
    paquete = RAIZ / "package.json"
    if paquete.is_file():
        scripts = json.loads(paquete.read_text(encoding="utf-8")).get("scripts", {})
        for s in ("lint", "typecheck", "test", "build"):
            if s in scripts and (not rapido or s in ("lint", "typecheck")):
                lista.append((f"npm run {s}", ["npm", "run", s]))
    tests_py = list((RAIZ / "tests").glob("test_*.py")) if (RAIZ / "tests").is_dir() else []
    if tests_py and (not rapido or TESTS_RAPIDOS):
        lista.append(("pytest", [sys.executable, "-m", "pytest", "-q"]))
    # Solo los .py guardados en git (compileall recorría también lo ignorado: 9 s con 8 GB de datos), compilados
    # dentro de este mismo script: ni comillas de git con tildes ni límite de la línea de órdenes de Windows.
    if py_guardados():
        lista.append(("python compila", [sys.executable, str(Path(__file__).resolve()), "--compilar"]))
    if (RAIZ / "gradlew").is_file() and not rapido:
        gradle = RAIZ / ("gradlew.bat" if sys.platform == "win32" else "gradlew")
        lista.append(("gradle test", [str(gradle), "test"]))
    lista += [(n, o) for n, o, r in PROPIAS if r or not rapido]
    lista.append(("secretos en lo preparado (gitleaks)", [sys.executable, str(Path(__file__).resolve()), "--preparado"]))
    if not rapido:
        lista.append(("secretos (gitleaks, como la CI)", [sys.executable, str(Path(__file__).resolve()), "--secretos"]))
    return lista


def main():
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapido", action="store_true", help="solo lo rápido (antes de cada commit)")
    ap.add_argument("--compilar", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--secretos", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--preparado", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.compilar:
        return compilar()
    if a.secretos or a.preparado:
        return secretos(preparado=a.preparado)

    rojo = False
    fallos = documentos()
    print(("✗" if fallos else "✓") + " documentos")
    for f in fallos:
        print(f"    {f}")
    rojo |= bool(fallos)

    for nombre, orden in detectadas(a.rapido):
        codigo, salida = ejecutar(orden)
        print(("✓ " if codigo == 0 else "✗ ") + nombre)
        for linea in salida.splitlines() if codigo == 0 else []:
            if linea.startswith("aviso:"):  # lo que se ha saltado (p. ej. en la CI), a la vista
                print(f"    {linea}")
        if codigo != 0:
            rojo = True
            for linea in salida.splitlines():
                print(f"    {linea}")

    print("\nEN ROJO: no se guarda ni se da por terminado." if rojo else "\nTodo en verde.")
    return 1 if rojo else 0


if __name__ == "__main__":
    sys.exit(main())
