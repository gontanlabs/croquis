"""Fase 1 de punta a punta: el escaneo del iPad (RoomPlan) más las medidas del láser → modelo → láminas EA.01–EA.04.

El escaneo da la forma; las cotas, el láser (banco del 30-12: el escaneo deja el 53 % de las paredes a 2 cm). Tras
`roomplan.importar`, las paredes van a escuadra: cada vertical tiene su x y cada horizontal su y. Por cada eje, mínimos
cuadrados lineales con:
- lo que dice el escaneo, cada pared en su sitio (σ = 3 cm) y cada tabique de 10 cm (σ = 2 cm);
- cada luz del láser entre las dos caras que corta (σ = 2 mm: GLM 40-31 tecleado, ±1,5 mm de ficha más el apoyo);
- el grosor de tabique medido con cinta en una puerta (σ = 2 mm).
La covarianza da el margen de cada cota (`roomplan._Planta.margen`): las que pasan de ±5 mm salen con «≈» (C-015).
Las paredes que no van a escuadra se quedan como el escaneo, y sus cotas con «≈». Una luz que no cuadra con el escaneo
(más de 13 cm) o con las demás luces (más de 3σ del láser tras el ajuste) va a `sospechosas`: «vuelve a medirla».

    python fase1.py <room.json> <respuestas.json> <salida.dxf> [--plantilla-minima] [--pdf]

`respuestas.json`: las de `estado.json` del servidor (`{"luz-x:SALÓN": 5.0, "altura:SALÓN": 2.5, "grosor:0": 0.1}`),
con los id de `ipad._tareas`. `--plantilla-minima` dibuja en una plantilla de prueba (`plantilla_minima.py`) en vez de
la del estudio; `--pdf` imprime además las cuatro láminas con AutoCAD (`imprimir.py`).
"""
from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

import numpy as np

import roomplan

SIGMA_ESCANEO = 0.03
SIGMA_TABIQUE = 0.02
SIGMA_LASER = 0.002
SIGMA_CINTA = 0.002
NO_CUADRA = 3 * 2 ** 0.5 * SIGMA_ESCANEO      # una luz más lejos que esto del escaneo: «vuelve a medirla»


def _numero(v):
    try:
        return float(str(v).replace(',', '.'))
    except (TypeError, ValueError):
        return None


def ajustar(r, respuestas: dict) -> dict:
    """El ajuste que se pasa a `roomplan.importar(r, ajuste=…)`: posición y grosor de cada pared, alturas, fachada,
    covarianzas por eje y las luces que no cuadran con el escaneo."""
    pl0 = roomplan.importar(r)
    res = {k: _numero(v) for k, v in (respuestas or {}).items()}
    grosores = {}
    for k, v in res.items():
        if k.startswith('grosor:') and v and v > 0:
            i = int(k.split(':', 1)[1])
            if i < len(pl0.puertas) and pl0.puertas[i].get('pared') is not None:
                grosores[pl0.puertas[i]['pared']] = v
    # Las luces: entre las dos caras que corta el segmento que pidió Croquis (el de `ipad._tareas`)
    luces, sospechosas = {0: [], 1: []}, []
    for n, est in pl0.estancias.items():
        x0, y0, x1, y1 = est.bounds
        for eje, clave, (a, b, otro) in ((0, 'luz-x', (x0, x1, (y0 + y1) / 2)), (1, 'luz-y', (y0, y1, (x0 + x1) / 2))):
            v = res.get(f'{clave}:{n}')
            if not v or v <= 0:
                continue
            ca, cb = pl0._cara(a, eje, otro), pl0._cara(b, eje, otro)
            if ca is None or cb is None:
                continue                      # la luz no acaba en paredes a escuadra: no se usa
            if abs(v - (b - a)) > NO_CUADRA:
                sospechosas.append({'id': f'{clave}:{n}', 'valor': v, 'escaneo': round(b - a, 3)})
            luces[eje].append((cb, ca, v, f'{clave}:{n}'))
    out = {'paredes': {}, 'cov': {}, 'sospechosas': sospechosas,
           'alturas': {k.split(':', 1)[1]: v for k, v in res.items() if k.startswith('altura:') and v and v > 0},
           'fachada': res.get('fachada') if (res.get('fachada') or 0) > 0 else None}
    for eje in (0, 1):
        mias = [p for p in pl0.paredes if p.eje == eje]
        claves = [('pos', p.indice) for p in mias] + [('grosor', p.indice) for p in mias if p.tipo == 'tabique']
        idx = {k: i for i, k in enumerate(claves)}
        filas, b, w, laser = [], [], [], []
        for p in mias:                         # lo que dice el escaneo
            f = np.zeros(len(claves)); f[idx[('pos', p.indice)]] = 1
            filas.append(f); b.append(p.a[eje]); w.append(SIGMA_ESCANEO ** -2)
            if p.tipo == 'tabique':
                f = np.zeros(len(claves)); f[idx[('grosor', p.indice)]] = 1
                g = grosores.get(p.indice)
                filas.append(f); b.append(g or roomplan.TABIQUE); w.append((SIGMA_CINTA if g else SIGMA_TABIQUE) ** -2)
        for cb, ca, v, ident in luces[eje]:    # lo que dice el láser
            laser.append((len(filas), ident, v))
            f = np.zeros(len(claves))
            for k, c in cb:
                f[idx[k]] += c
            for k, c in ca:
                f[idx[k]] -= c
            filas.append(f); b.append(v); w.append(SIGMA_LASER ** -2)
        if not claves:
            continue
        A, b, W = np.array(filas), np.array(b), np.array(w)
        N = A.T @ (A * W[:, None])
        C = np.linalg.inv(N)
        x = C @ (A.T @ (W * b))
        out['cov'][eje] = {'indices': idx, 'C': C}
        ya = {s['id'] for s in sospechosas}
        for fila, ident, v in laser:           # una luz que no cuadra con las demás (3σ): una de ellas está mal
            if abs(A[fila] @ x - v) > 3 * SIGMA_LASER and ident not in ya:
                sospechosas.append({'id': ident, 'valor': v, 'modelo': round(float(A[fila] @ x), 3)})
        for p in mias:
            d = out['paredes'].setdefault(p.indice, {})
            d['pos'] = float(x[idx[('pos', p.indice)]])
            if p.tipo == 'tabique':
                d['grosor'] = float(x[idx[('grosor', p.indice)]])
    return out


def planta(r, respuestas: dict, desplazar=(0.0, 0.0)):
    return roomplan.importar(r, desplazar, ajuste=ajustar(r, respuestas))


def laminas(r, respuestas: dict, salida, conf=None, cajetin=None):
    """DXF con las cuatro láminas (distribución, cotas, alzado y sección) del escaneo ajustado con el láser."""
    from planos import laminas as _laminas
    from prueba_roomplan import elegir
    aj = ajustar(r, respuestas)
    seccion, alzado = elegir(roomplan.importar(r, ajuste=aj))
    caj = cajetin or {'fecha': datetime.date.today().strftime('%d/%m/%Y'), 'promotor': '', 'referencia': '',
                      'direccion': ''}
    dxf = _laminas(None, salida, caj, seccion, alzado, conf=conf,
                   crear_planta=lambda d: roomplan.importar(r, d, ajuste=aj))
    return dxf, aj


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    room, resp, salida = (Path(a) for a in argv[:3])
    r = roomplan.leer(room)
    respuestas = json.loads(resp.read_text(encoding='utf-8'))
    respuestas = respuestas.get('respuestas', respuestas)
    conf = None
    if '--plantilla-minima' in argv:
        from plantilla_minima import crear
        conf = crear(salida.with_name('plantilla-minima.dxf'))
    dxf, aj = laminas(r, respuestas, salida, conf=conf)
    for s in aj['sospechosas']:
        if 'escaneo' in s:
            print(f'¡Ojo! {s["id"]} = {s["valor"]:.3f} y el escaneo dice {s["escaneo"]:.3f}: vuelve a medirla.')
        else:
            print(f'¡Ojo! {s["id"]} = {s["valor"]:.3f} no cuadra con las demás medidas (el modelo da '
                  f'{s["modelo"]:.3f}): vuelve a medirla, o la de la estancia de al lado.')
    print(f'Láminas: {dxf}')
    if '--pdf' in argv:
        from estudio import leer_config
        from imprimir import imprimir
        lam = (conf or leer_config())['laminas']
        for p in imprimir(dxf, [lam[k] for k in ('distribucion', 'cotas', 'alzado', 'seccion')]):
            print(f'PDF: {p}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
