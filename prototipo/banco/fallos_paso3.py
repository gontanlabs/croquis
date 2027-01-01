"""Reparte las paredes que no llegan a 2 cm en tres grupos según su error con signo (+ hacia dentro de la estancia).

El resumen (`resumen.json`) solo trae agregados por casa; el error de cada pared está en los `paso3*.json` que `todo.py`
deja junto a él, en la carpeta de cada casa (`paso3.json` para `base`, `paso3_<variante>.json` para el resto).

    python banco/fallos_paso3.py levantamientos/arkitscenes/resumen.json

Por pared se toma el error de mayor valor absoluto de sus tres puntos. Grupos (mm): `dentro` (> 20 hacia dentro),
`fuera` (> 20 hacia fuera) y `grandes` (> 80 en cualquier sentido; no cuentan en los otros dos).
Si casi todo cae en uno de los dos primeros, un desplazamiento fijo lo arregla; si cae en `grandes`, no.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

UMBRAL_MM = 20
GRANDE_MM = 80


def clasificar(errores_mm) -> str | None:
    """Grupo de una pared según sus errores con signo; None si llega a 2 cm."""
    if not errores_mm:
        return None
    e = max(errores_mm, key=abs)
    if abs(e) > GRANDE_MM:
        return 'grandes'
    if e > UMBRAL_MM:
        return 'dentro'
    if e < -UMBRAL_MM:
        return 'fuera'
    return None


def repartir(paredes) -> dict:
    """Cuenta las paredes (filas de `paso3.probar`) por grupo; las que no tienen cara no entran."""
    r = {'dentro': 0, 'fuera': 0, 'grandes': 0, 'bien': 0}
    for p in paredes:
        if 'error_mm' not in p:
            continue
        r[clasificar(p['error_mm']) or 'bien'] += 1
    return r


def por_variante(resumen: dict, carpeta: Path) -> dict:
    """{variante: reparto sumado de todas las casas}, leyendo los paso3*.json de cada casa."""
    total: dict[str, dict] = {}
    for casa, datos in resumen.items():
        if not isinstance(datos, dict):
            continue
        for variante in datos.get('variantes', {}):
            f = Path(carpeta) / casa / ('paso3.json' if variante == 'base' else f'paso3_{variante}.json')
            if not f.exists():
                continue
            t = total.setdefault(variante, {'dentro': 0, 'fuera': 0, 'grandes': 0, 'bien': 0})
            for k, v in repartir(json.loads(f.read_text(encoding='utf-8'))).items():
                t[k] += v
    return total


def informe(total: dict) -> str:
    filas = []
    for v, t in total.items():
        n = sum(t.values())
        pc = f'{(n - t["bien"]) / n * 100:.0f} %' if n else '—'
        filas.append(f'{v}: {n} paredes; fallan {pc} → dentro {t["dentro"]}, fuera {t["fuera"]}, '
                     f'grandes {t["grandes"]}, bien {t["bien"]}')
    return '\n'.join(filas)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ruta = Path(sys.argv[1])
    print(informe(por_variante(json.loads(ruta.read_text(encoding='utf-8')), ruta.parent)))
