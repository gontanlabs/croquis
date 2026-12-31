"""Prueba del paso 4 (medidas guiadas con láser y ajuste del plano) con el banco, simulando el láser de mano.

Se toman las paredes de referencia del láser Faro (`arkit.paredes_referencia`), se arma la estancia, se simulan dos
medidas de láser por estancia (largo y ancho) con ruido inventado de ±3 mm (semilla fija) y se ajusta el plano con
el mismo ajuste de `vivienda.py`. Devuelve el error por estancia en mm: la mayor diferencia entre una distancia del
plano ajustado y la misma distancia de la referencia (no depende de dónde ni cómo gire el plano).

    python banco/paso4.py <escaneo> [...]
"""
from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import arkit  # noqa: E402
from vivienda import Vivienda  # noqa: E402

RUIDO = 0.003        # ±3 mm, uniforme


def medir_y_ajustar(estancias: dict[str, list[tuple[float, float]]], semilla=0, ruido=RUIDO) -> dict[str, float]:
    """`estancias`: esquinas reales (m) de cada estancia rectangular, en orden. Por estancia, dos medidas de láser
    (dos lados contiguos) con ruido uniforme ±`ruido`; ajuste con `Vivienda`. Devuelve {estancia: error máximo, mm}."""
    rng = np.random.default_rng(semilla)
    err = {}
    for nombre, pts in estancias.items():
        n = [f'{nombre}{i}' for i in range(len(pts))]
        real = dict(zip(n, pts))
        medidas = [{'de': a, 'a': b, 'valor': math.dist(real[a], real[b]) + float(rng.uniform(-ruido, ruido)),
                    'modo': 'laser'} for a, b in ((n[0], n[1]), (n[1], n[2]))]
        # croquis: la estancia dibujada a ojo (unos centímetros fuera de sitio)
        croquis = {k: [x + float(rng.uniform(-0.05, 0.05)), y + float(rng.uniform(-0.05, 0.05))]
                   for k, (x, y) in real.items()}
        viv = Vivienda({'estancias': {nombre: {'esquinas': n, 'croquis': croquis}},
                        'medidas': medidas, 'puertas': []})
        viv.ajustar()
        err[nombre] = 1000 * max(abs(math.dist(viv.p[a], viv.p[b]) - math.dist(real[a], real[b]))
                                 for a, b in itertools.combinations(n, 2))
    return err


def rectangulo_de_paredes(paredes) -> list[tuple[float, float]]:
    """Estancia rectangular que encierran las paredes de referencia, orientada según la más larga."""
    w = max(paredes, key=lambda p: p['t1'] - p['t0'])
    n = np.array(w['n']); u = np.array([n[1], -n[0]])
    ext = []
    for p in paredes:
        pn, pu = np.array(p['n']), np.array([p['n'][1], -p['n'][0]])
        for t in (p['t0'], p['t1']):
            q = pn * p['o'] + pu * t
            ext.append((q @ u, q @ n))
    e = np.array(ext)
    (u0, n0), (u1, n1) = e.min(0), e.max(0)
    return [tuple(float(v) for v in u * a + n * b) for a, b in ((u0, n0), (u1, n0), (u1, n1), (u0, n1))]


def probar(c: Path, semilla=0) -> dict[str, float]:
    """Una casa del banco: paredes de referencia del Faro (o del láser proyectado) -> error por estancia, mm."""
    c = Path(c)
    if (c / 'faro.npy').exists():
        L = np.load(c / 'faro.npy').astype(float)
    else:
        L = arkit.cargar(c)[0].astype(float)
    return medir_y_ajustar({c.name: rectangulo_de_paredes(arkit.paredes_referencia(L))}, semilla)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for a in sys.argv[1:]:
        print(Path(a).name, {k: round(v, 1) for k, v in probar(Path(a)).items()})
