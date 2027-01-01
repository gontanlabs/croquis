"""Pasa el banco entero por todas las casas descargadas y deja el resumen en levantamientos/arkitscenes/resumen.json.

Por casa: error del sensor por distancia (fotograma a fotograma), encaje del Faro y prueba del paso 3, tal cual y
con cada mejora (`VARIANTES`: sesgo del sensor corregido, caras sin reflejos y las dos).

    python banco/todo.py              → las casas que faltan
    python banco/todo.py --una        → solo la siguiente que falte (para soltar el turno pesado entre casas)
    python banco/todo.py --paso4      → tras el paso 3, el paso 4 (láser simulado) en cada casa ya pasada
    python banco/todo.py --informe    → solo la tabla por casas de cada variante (criterio del 95 % a 2 cm)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arkit   # noqa: E402
import faro    # noqa: E402
import paso3   # noqa: E402
import paso4   # noqa: E402
import fallos_paso3  # noqa: E402
from informe_casas import tabla_casas  # noqa: E402

RAIZ = faro.RAIZ
VARIANTES = {'base': {'sesgo': False}, 'sesgo': {'sesgo': True}, 'continua': {'sesgo': False, 'continua': True},
             'ambas': {'sesgo': True, 'continua': True}}


def casa(c: Path):
    r = {'escaneo': c.name}
    arkit.cargar(c)
    r['sensor'] = arkit.por_fotograma(c)
    if not (c / 'faro.npy').exists():
        r['encaje'] = faro.preparar(c)
    r['variantes'] = {}
    for nombre, opciones in VARIANTES.items():
        pr = paso3.probar(c, **opciones)
        sufijo = '' if nombre == 'base' else f'_{nombre}'
        (c / f'paso3{sufijo}.json').write_text(json.dumps(pr, ensure_ascii=False, indent=1), encoding='utf-8')
        res = paso3.resumen(pr)
        ok = [x for x in pr if 'error_mm' in x]
        res['sesgo_mm'] = round(float(np.median([x['error_mm'][1] for x in ok])), 1) if ok else None
        r['variantes'][nombre] = res
    r['paso3'] = r['variantes']['base']
    return r


def pasar_paso4(todo: dict, raiz: Path = RAIZ, probar=None) -> None:
    """Paso 4 en cada casa ya pasada por el paso 3 (con `variantes`): deja `todo[casa]['paso4']` = {estancia: mm}
    o `{'error': ...}` si esa casa falla (no para las demás)."""
    probar = probar or paso4.probar
    for k, r in sorted(todo.items()):
        if 'variantes' not in r:
            continue
        try:
            r['paso4'] = {e: round(v, 1) for e, v in probar(raiz / k).items()}
        except Exception as e:
            r['paso4'] = {'error': repr(e)}


def lineas_paso4(todo: dict) -> str:
    """Una línea por casa con su resultado del paso 4 (peor error por estancia, mm, frente al listón de 5 mm)."""
    filas = []
    for k, r in sorted(todo.items()):
        p = r.get('paso4')
        if p is None:
            continue
        if 'error' in p:
            filas.append(f'{k}: paso 4 falló ({p["error"]})')
            continue
        peor = max(p.values(), default=None)
        if peor is None:
            filas.append(f'{k}: paso 4 sin estancias')
        else:
            filas.append(f'{k}: paso 4 peor error {peor:.1f} mm en {len(p)} estancia(s) '
                         f'({"dentro" if peor <= 5 else "fuera"} de ±5 mm)')
    return '\n'.join(filas)


def informe(todo: dict, carpeta: Path | None = None) -> str:
    """Una tabla por variante, con las casas de peor a mejor; con `carpeta`, al final el reparto de paredes que fallan."""
    partes = []
    for nombre in VARIANTES:
        filas = [dict(r['variantes'][nombre], casa=k) for k, r in sorted(todo.items()) if nombre in r.get('variantes', {})]
        if not filas:
            continue
        dentro = [f['dentro_2cm'] for f in filas if f.get('dentro_2cm') is not None]
        media = f'{sum(dentro) / len(dentro) * 100:.0f} %' if dentro else '—'
        partes.append(f'## {nombre} (media de las casas a 2 cm: {media})\n' + tabla_casas(filas))
    if carpeta is not None:
        fallos = fallos_paso3.informe(fallos_paso3.por_variante(todo, carpeta))
        if fallos:
            partes.append('## Paredes que fallan (dentro, fuera, grandes, bien)\n' + fallos)
    p4 = lineas_paso4(todo)
    if p4:
        partes.append('## Paso 4 (láser simulado, ±5 mm)\n' + p4)
    return '\n\n'.join(partes)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    f = RAIZ / 'resumen.json'
    todo = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    if '--informe' in sys.argv:
        print(informe(todo, RAIZ)); sys.exit()
    for c in sorted(p for p in RAIZ.iterdir() if p.is_dir() and p.name.isdigit()):
        if c.name in todo and 'variantes' in todo[c.name] and '--de-nuevo' not in sys.argv:
            continue
        try:
            todo[c.name] = casa(c)
        except Exception as e:                       # una casa que falla no para las demás
            todo[c.name] = {'escaneo': c.name, 'error': repr(e)}
        f.write_text(json.dumps(todo, ensure_ascii=False, indent=1), encoding='utf-8')
        print(json.dumps(todo[c.name], ensure_ascii=False), flush=True)
        if '--una' in sys.argv:       # una casa por turno pesado: suelta el turno entre casa y casa (30-12)
            break
    if '--paso4' in sys.argv:
        pasar_paso4(todo)
        f.write_text(json.dumps(todo, ensure_ascii=False, indent=1), encoding='utf-8')
        print(lineas_paso4(todo), flush=True)
