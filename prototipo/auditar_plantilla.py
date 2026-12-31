"""Audita un DXF de plantilla y avisa de lo que suele fallar al sacar planos.

    python prototipo/auditar_plantilla.py plantilla.dxf [--config estudio.json] [--capa-cuadro NOMBRE]

Una línea por hallazgo, «GRAVE» o «AVISO». Devuelve 1 si hay algo grave (0 si no, 2 si no se puede abrir el DXF).

Graves: estilos de texto con fuente SHX, estilos de impresión (plot_style_name) que no existen en la plantilla y
falta de la capa del cuadro de superficies (`cuadro.capa` de la configuración del estudio; si no se da ni
`--config` ni `--capa-cuadro`, se usa `~/.croquis/estudio.json` si existe, y si no esa comprobación se omite).
Avisos: imágenes, WIPEOUT y tablas (ACAD_TABLE).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from estudio import CONFIG, abrir_dxf

GRAVE, AVISO = 'GRAVE', 'AVISO'


def _estilos_shx(doc) -> list[tuple[str, str]]:
    res = []
    for e in doc.styles:
        if e.dxf.flags & 1:                     # definición de forma (.shp), no de texto
            continue
        for f in (e.dxf.get('font', ''), e.dxf.get('bigfont', '')):
            if f and f.lower().endswith('.shx'):
                res.append((e.dxf.name, f))
    return res


def _estilos_impresion_ausentes(doc) -> list[str]:
    """Capas y entidades cuyo estilo de impresión (por manejador) no está en el diccionario de la plantilla."""
    validos = set()
    for clave in doc.plotstyles.keys():
        v = doc.plotstyles.get(clave)           # entidad, o un manejador (texto) si la entidad no existe
        if hasattr(v, 'dxf') and v.is_alive:
            validos.add(v.dxf.handle)
    res = []
    for e in doc.entitydb.values():
        if not e.is_alive or not e.dxf.hasattr('plotstyle_handle'):
            continue
        if e.dxftype() != 'LAYER' and e.dxf.get('plotstyle_enum', 3) != 3:
            continue                            # por capa, por bloque o normal: no usa manejador propio
        h = e.dxf.plotstyle_handle
        if h not in validos:
            donde = f'capa «{e.dxf.name}»' if e.dxftype() == 'LAYER' else f'{e.dxftype()} {e.dxf.handle}'
            res.append(f'{donde} (manejador {h})')
    return res


def auditar(doc, capa_cuadro: str | None = None) -> list[tuple[str, str]]:
    """Lista de (gravedad, texto)."""
    h: list[tuple[str, str]] = []
    for nombre, fuente in _estilos_shx(doc):
        h.append((GRAVE, f'estilo de texto «{nombre}» con fuente SHX «{fuente}»'))
    for donde in _estilos_impresion_ausentes(doc):
        h.append((GRAVE, f'estilo de impresión que no existe en la plantilla: {donde}'))
    cuenta: dict[str, int] = {}
    for e in doc.entitydb.values():
        if e.is_alive and e.dxftype() in ('IMAGE', 'WIPEOUT', 'ACAD_TABLE'):
            cuenta[e.dxftype()] = cuenta.get(e.dxftype(), 0) + 1
    nombres = {'IMAGE': 'imágenes', 'WIPEOUT': 'WIPEOUT', 'ACAD_TABLE': 'tablas'}
    for tipo, n in cuenta.items():
        h.append((AVISO, f'{n} {nombres[tipo]} ({tipo}) en la plantilla'))
    if capa_cuadro is not None and capa_cuadro not in doc.layers:
        h.append((GRAVE, f'falta la capa del cuadro de superficies «{capa_cuadro}»'))
    return h


def _capa_cuadro(config: str | None, capa: str | None) -> str | None:
    if capa:
        return capa
    ruta = Path(config) if config else CONFIG
    if ruta.exists():
        return json.loads(ruta.read_text(encoding='utf-8')).get('cuadro', {}).get('capa')
    if config:
        raise FileNotFoundError(f'no existe la configuración {config}')
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('dxf', help='DXF de la plantilla')
    ap.add_argument('--config', help='estudio.json del que leer cuadro.capa')
    ap.add_argument('--capa-cuadro', help='nombre de la capa del cuadro (si no, el de la configuración)')
    a = ap.parse_args(argv)
    try:
        capa = _capa_cuadro(a.config, a.capa_cuadro)
        doc = abrir_dxf(a.dxf)
    except Exception as e:                      # fichero ausente, DXF roto, configuración mala
        print(f'ERROR: {e}')
        return 2
    if capa is None:
        print('AVISO: sin configuración ni --capa-cuadro: no se comprueba la capa del cuadro')
    hallazgos = auditar(doc, capa)
    for g, t in hallazgos:
        print(f'{g}: {t}')
    if not hallazgos:
        print('Sin hallazgos')
    return 1 if any(g == GRAVE for g, _ in hallazgos) else 0


if __name__ == '__main__':
    sys.exit(main())
