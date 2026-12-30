"""Fase 1 de punta a punta: el escaneo del iPad (RoomPlan) más las medidas del láser → modelo → láminas EA.01–EA.04.

El escaneo da la forma; las cotas, el láser (banco del 30-12: el escaneo deja el 53 % de las paredes a 2 cm). Tras
`roomplan.importar`, las paredes van a escuadra: cada vertical tiene su x y cada horizontal su y. Por cada eje, mínimos
cuadrados lineales con:
- lo que dice el escaneo, cada pared en su sitio (σ = 3 cm) y cada tabique de 10 cm (σ = 2 cm);
- cada luz del láser entre las dos caras que corta (σ = 2 mm: GLM 40-31 tecleado, ±1,5 mm de ficha más el apoyo);
- el grosor de tabique medido con cinta en una puerta (σ = 2 mm).
La covarianza da el margen de cada cota (`roomplan._Planta.margen`): las que pasan de ±5 mm salen con «≈» (C-015).
Las paredes que no van a escuadra se quedan como el escaneo, y sus cotas con «≈», salvo que el iPad diga que son rectas
o que no existen (`giro:<id>`, `roomplan._enderezar`): entonces se enderezan antes del ajuste. Una luz que no cuadra con el escaneo
(más de 13 cm), que no acaba en paredes a escuadra o que no cuadra con las demás luces (más de 3σ del láser; todas las
que no cuadran) no entra en el ajuste y va a `sospechosas`: «vuelve a medirla». Sus cotas salen así con «≈».

    python fase1.py <room.json> <respuestas.json> <salida.dxf> [--plantilla-minima] [--pdf]

`respuestas.json`: las de `estado.json` del servidor (`{"luz-x:SALÓN": 5.0, "altura:SALÓN": 2.5, "grosor:0": 0.1}`),
con los id de `ipad._tareas`. `--plantilla-minima` dibuja en una plantilla de prueba (`plantilla_minima.py`) en vez de
la del estudio; `--pdf` imprime además las láminas en PDF (`imprimir.py`, sin AutoCAD).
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
    giros = {k.split(':', 1)[1]: v for k, v in (respuestas or {}).items() if k.startswith('giro:')}
    pl0 = roomplan.importar(r, giros=giros)          # las paredes torcidas, como las contestó el iPad
    res = {k: _numero(v) for k, v in (respuestas or {}).items() if not k.startswith('giro:')}
    grosores = {}
    for k, v in res.items():
        if k.startswith('grosor:') and v and v > 0:
            i = int(k.split(':', 1)[1])
            if i < len(pl0.puertas) and pl0.puertas[i].get('pared') is not None:
                grosores[pl0.puertas[i]['pared']] = v
    # Lo que se fía del escaneo cada pared: una enderezada (roomplan._enderezar) puede ir en cualquier punto del salto
    # entre los dos tramos que unía
    sigma = {p.indice: float(np.hypot(SIGMA_ESCANEO, getattr(p, 'salto', 0.0) / 2)) for p in pl0.paredes}
    # Las luces: entre las dos caras que corta el segmento que pidió Croquis (el de `ipad._tareas`)
    luces, sospechosas = {0: [], 1: []}, []
    for n, est in pl0.estancias.items():
        for eje, clave in ((0, 'luz-x'), (1, 'luz-y')):
            v, seg = res.get(f'{clave}:{n}'), roomplan.luz(est, eje)
            if not v or v <= 0 or seg is None:
                continue
            a, b, otro = seg
            ca, cb = pl0._cara(a, eje, otro), pl0._cara(b, eje, otro)
            if ca is None or cb is None:
                sospechosas.append({'id': f'{clave}:{n}', 'valor': v, 'sin_cara': True})   # no acaba en paredes a escuadra
                continue
            duda = max(sigma[k[1]] for k, _ in ca + cb if k[0] == 'pos') / SIGMA_ESCANEO
            if abs(v - (b - a)) > NO_CUADRA * duda:   # no cuadra con el escaneo (o una errata: «5000»): fuera del ajuste
                sospechosas.append({'id': f'{clave}:{n}', 'valor': v, 'escaneo': round(b - a, 3)})
                continue
            luces[eje].append((cb, ca, v, f'{clave}:{n}'))
    out = {'paredes': {}, 'cov': {}, 'sospechosas': sospechosas, 'giros': giros,
           'puntos': {n: tuple(e.representative_point().coords[0]) for n, e in pl0.estancias.items()},
           'alturas': {k.split(':', 1)[1]: v for k, v in res.items() if k.startswith('altura:') and v and v > 0},
           'fachada': res.get('fachada') if (res.get('fachada') or 0) > 0 else None}
    for eje in (0, 1):
        mias = [p for p in pl0.paredes if p.eje == eje]
        claves = [('pos', p.indice) for p in mias] + [('grosor', p.indice) for p in mias if p.tipo == 'tabique']
        if not claves:
            continue
        idx = {k: i for i, k in enumerate(claves)}
        filas, b, w = [], [], []
        for p in mias:                         # lo que dice el escaneo
            f = np.zeros(len(claves)); f[idx[('pos', p.indice)]] = 1
            filas.append(f); b.append(p.a[eje]); w.append(sigma[p.indice] ** -2)
            if p.tipo == 'tabique':
                f = np.zeros(len(claves)); f[idx[('grosor', p.indice)]] = 1
                g = grosores.get(p.indice)
                filas.append(f); b.append(g or roomplan.TABIQUE); w.append((SIGMA_CINTA if g else SIGMA_TABIQUE) ** -2)
        laser = []
        for cb, ca, v, ident in luces[eje]:    # lo que dice el láser
            f = np.zeros(len(claves))
            for k, c in cb:
                f[idx[k]] += c
            for k, c in ca:
                f[idx[k]] -= c
            laser.append((f, v, ident))
        while True:
            # Luces que no cuadran con las demás (más de 3σ): no se sabe cuál de ellas está mal, así que salen todas del
            # ajuste (sus cotas, con «≈») y se vuelve a ajustar sin ellas
            A = np.array(filas + [f for f, _, _ in laser])
            bb = np.array(b + [v for _, v, _ in laser])
            W = np.array(w + [SIGMA_LASER ** -2] * len(laser))
            C = np.linalg.inv(A.T @ (A * W[:, None]))
            x = C @ (A.T @ (W * bb))
            res_l = [abs(f @ x - v) for f, v, _ in laser]
            if not laser or max(res_l) <= 3 * SIGMA_LASER:
                break
            for (f, v, ident), r_ in zip(laser, res_l):
                if r_ > 3 * SIGMA_LASER:
                    sospechosas.append({'id': ident, 'valor': v, 'modelo': round(float(f @ x), 3)})
            laser = [l_ for l_, r_ in zip(laser, res_l) if r_ <= 3 * SIGMA_LASER]
        out['cov'][eje] = {'indices': idx, 'C': C}
        for p in mias:
            d = out['paredes'].setdefault(p.indice, {})
            d['pos'] = float(x[idx[('pos', p.indice)]])
            if p.tipo == 'tabique':
                d['grosor'] = float(x[idx[('grosor', p.indice)]])
    return out


def planta(r, respuestas: dict, desplazar=(0.0, 0.0)):
    return roomplan.importar(r, desplazar, ajuste=ajustar(r, respuestas))


def laminas(r, respuestas: dict, salida, conf=None, cajetin=None):
    """DXF con las láminas (distribución, cotas, alzados y secciones, C-007) del escaneo ajustado con el láser. En
    `aj['hojas']`, las presentaciones por imprimir; en `aj['sin_sitio']`, las cotas y vistas que no caben; en
    `aj['sin_vista']`, lo que no sale acotado en ninguna sección ni alzado."""
    from planos import laminas as _laminas
    from vistas import elegir, sin_vista
    aj = ajustar(r, respuestas)
    pl = roomplan.importar(r, ajuste=aj)
    seccion, alzado = elegir(pl)
    aj['sin_vista'] = sin_vista(pl, seccion, alzado)     # lo que no sale acotado en ninguna vista (C-007)
    caj = cajetin or {'fecha': datetime.date.today().strftime('%d/%m/%Y'), 'promotor': '', 'referencia': '',
                      'direccion': ''}
    aj['sin_sitio'] = []                     # cotas que no caben en la planta sin pisar otras
    aj['hojas'] = []
    dxf = _laminas(None, salida, caj, seccion, alzado, conf=conf,
                   crear_planta=lambda d: roomplan.importar(r, d, ajuste=aj), avisos=aj['sin_sitio'],
                   hojas=aj['hojas'])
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
        if s.get('sin_cara'):
            print(f'¡Ojo! {s["id"]} no acaba en paredes a escuadra: no se ha usado.')
        elif 'escaneo' in s:
            print(f'¡Ojo! {s["id"]} = {s["valor"]:.3f} y el escaneo dice {s["escaneo"]:.3f}: vuelve a medirla.')
        else:
            print(f'¡Ojo! {s["id"]} = {s["valor"]:.3f} no cuadra con las demás medidas (el modelo da '
                  f'{s["modelo"]:.3f}): vuelve a medirla, o la de la estancia de al lado.')
    for c in aj['sin_sitio']:
        if isinstance(c, dict) and c.get('no_cabe'):
            print(f'¡Ojo! {c["vista"]}: es más grande que su lámina a 1/50.')
        else:
            print(f'¡Ojo! {c}: no cabe sin pisar otras y no se ha dibujado.')
    for t in aj['sin_vista']:
        print(f'¡Ojo! {t}: no sale acotada en ninguna sección ni alzado.')
    print(f'Láminas: {dxf}')
    if '--pdf' in argv:
        from imprimir import imprimir
        for p in imprimir(dxf, aj['hojas']):
            print(f'PDF: {p}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
