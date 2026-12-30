"""Secciones y alzados elegidos solos (C-007, C-006; `docs/specs/secciones-y-alzados.md`).

«Las suficientes para que se entienda todo y no se queden medidas por obtener» (Jose): cada cosa con altura tiene que
salir acotada en alguna vista. `pendientes` dice lo que no sale; `elegir` busca las vistas que lo dejan vacío.
`sin_vista` lo cuenta en palabras, para avisarlo.

Lo que acota cada vista (lo mismo que dibujan `planos.dibujar_seccion` y `planos.dibujar_alzado`):
- una sección, la altura de cada estancia que corta, el antepecho y el dintel de cada ventana que corta y la altura de
  cada puerta que corta;
- un alzado interior, la altura de su estancia y las de las puertas y ventanas de su pared.
"""
import math

import numpy as np
from shapely.geometry import LineString, Point

HUMEDAS = ('COCINA', 'BAÑO', 'ASEO')
MAX_SECCIONES = 4
LETRAS = 'ABCDEFGH'


def _pt(q):
    return Point(float(q[0]), float(q[1]))


def huecos_de_pared(pl, a, b):
    """Índices de las puertas y las ventanas que están en la pared `a`–`b` (las que dibuja su alzado)."""
    pare = LineString([tuple(map(float, a)), tuple(map(float, b))]).buffer(0.02)
    puertas = [i for i, pu in enumerate(pl.puertas) if any(all(pare.contains(_pt(q)) for q in jj) for jj in pu['todas'])]
    ventanas = [i for i, v in enumerate(pl.ventanas) if all(pare.contains(_pt(q)) for q in v['dentro'])]
    return puertas, ventanas


def _corta(geom, ls, minimo=0.05):
    return ls.intersection(geom).length > minimo


def _atraviesa(ls, a, b):
    """La línea cruza la pared del hueco (de `a` a `b`, a lo largo de ella), no va a lo largo."""
    d = np.subtract(ls.coords[-1], ls.coords[0]); e = np.subtract(b, a)
    return abs(d[0] * e[1] - d[1] * e[0]) / (np.linalg.norm(d) * np.linalg.norm(e)) >= 0.5


def cubre_seccion(pl, linea):
    ls = LineString(linea)
    return ({('altura', n) for n, e in pl.estancias.items() if _corta(e, ls)}
            | {('puerta', i) for i, p in enumerate(pl.puertas)
               if _corta(p['poligono'], ls, 0.01) and _atraviesa(ls, *p['jambas'])}
            | {('ventana', i) for i, v in enumerate(pl.ventanas)
               if _corta(v['poligono'], ls, 0.01) and _atraviesa(ls, *v['dentro'])})


def cubre_alzado(pl, estancia, pared):
    puertas, ventanas = huecos_de_pared(pl, *pared)
    return {('altura', estancia)} | {('puerta', i) for i in puertas} | {('ventana', i) for i in ventanas}


def todo(pl):
    return ({('altura', n) for n in pl.estancias} | {('puerta', i) for i in range(len(pl.puertas))}
            | {('ventana', i) for i in range(len(pl.ventanas))})


def pendientes(pl, secciones, alzados):
    """Lo que no sale acotado en ninguna vista: ('altura', estancia), ('puerta', i) o ('ventana', i)."""
    hecho = set()
    for s in secciones:
        hecho |= cubre_seccion(pl, s['linea'])
    for a in alzados:
        hecho |= cubre_alzado(pl, a['estancia'], a['pared'])
    return todo(pl) - hecho


def _limites(pl):
    pts = np.array([c for e in pl.estancias.values() for c in e.exterior.coords])
    return pts.min(0), pts.max(0)


def _franjas(pl, k):
    """(desde, hasta) en la coordenada `k` de lo macizo que va a lo largo de una línea con esa coordenada fija: cada
    pared paralela con su grosor (los tabiques a los dos lados del eje; la fachada, hacia fuera) y cada hueco de esas
    paredes con su polígono, que sale del muro."""
    from roomplan import _grosor
    out = []
    for p in pl.paredes:
        if abs(p.a[k] - p.b[k]) > 1e-6:
            continue
        if getattr(p, 'tipo', 'tabique') == 'fachada':
            out.append(tuple(sorted((float(p.a[k]), float(p.a[k] + p.fuera[k] * pl.fachada)))))
        else:
            out.append((float(p.a[k] - _grosor(p) / 2), float(p.a[k] + _grosor(p) / 2)))
    for pol, (a, b) in [(pu['poligono'], pu['jambas']) for pu in pl.puertas] + [(v['poligono'], v['dentro'])
                                                                                  for v in pl.ventanas]:
        if abs(a[k] - b[k]) < 1e-6:
            out.append((pol.bounds[k], pol.bounds[k + 2]))
    return out


def _candidatas(pl, vertical, paso=0.1, lejos=0.15):
    """Líneas de sección a escuadra que no van por dentro ni pegadas (a menos de `lejos`) a lo largo de un muro o de
    un hueco."""
    (x0, y0), (x1, y1) = _limites(pl)
    k = 0 if vertical else 1
    lo, hi = ((x0, x1) if vertical else (y0, y1))
    franjas = _franjas(pl, k)
    out = []
    for c in np.arange(lo + 0.3, hi - 0.3 + 1e-9, paso):
        if any(d - lejos < c < h + lejos for d, h in franjas):
            continue
        c = float(c)
        linea = ([(c, float(y0) - 1.2), (c, float(y1) + 1.2)] if vertical else [(float(x0) - 1.2, c), (float(x1) + 1.2, c)])
        out.append({'linea': linea, 'mirando': (1, 0) if vertical else (0, 1)})
    return out


PESO = {'altura': 1.0, 'ventana': 0.6, 'puerta': 0.4}


def _nota(cubre, falta):
    return sum(PESO[k] for k, _ in cubre & falta)


def _lados(est, minimo=0.3):
    cs = list(est.exterior.coords)[:-1]
    return [(a, b) for a, b in zip(cs, cs[1:] + cs[:1]) if math.dist(a, b) >= minimo]


def elegir(pl):
    """Las secciones y los alzados interiores de la planta: (secciones, alzados), dos listas de dicts para
    `planos.laminas`. Una sección longitudinal y una transversal; más secciones mientras quede una estancia sin cortar
    (hasta MAX_SECCIONES); un alzado de la cocina y de cada baño o aseo; alzados hasta que no quede nada pendiente; y,
    si aún queda algo que ninguna pared recoge, más secciones que lo corten."""
    falta = todo(pl)
    (x0, y0), (x1, y1) = _limites(pl)
    horizontal_larga = (x1 - x0) >= (y1 - y0)          # la longitudinal va a lo largo de la casa
    cand = {True: _candidatas(pl, True), False: _candidatas(pl, False)}
    for c in cand[True] + cand[False]:
        c['cubre'] = cubre_seccion(pl, c['linea'])
    secciones = []

    def tomar(c):
        nonlocal falta
        secciones.append(c)
        falta = falta - c['cubre']

    for vertical in (not horizontal_larga, horizontal_larga):   # longitudinal (línea horizontal si es ancha), transversal
        if cand[vertical]:
            tomar(max(cand[vertical], key=lambda c: (_nota(c['cubre'], falta), len(c['cubre']))))
    while len(secciones) < MAX_SECCIONES and any(k == 'altura' for k, _ in falta):
        todas = [c for c in cand[True] + cand[False] if c not in secciones]
        mejor = max(todas, key=lambda c: (sum(k == 'altura' for k, _ in c['cubre'] & falta), _nota(c['cubre'], falta)),
                    default=None)
        if mejor is None or not any(k == 'altura' for k, _ in mejor['cubre'] & falta):
            break
        tomar(mejor)

    alzados, usadas = [], set()

    def alzado(est, pared):
        nonlocal falta
        usadas.add((est, pared))
        cuantos = sum(a['estancia'] == est for a in alzados)
        titulo = f'Alzado interior {est.lower()}' + (f' {cuantos + 1}' if cuantos else '')
        alzados.append({'estancia': est, 'pared': pared, 'titulo': titulo})
        falta = falta - cubre_alzado(pl, est, pared)

    for n, e in sorted(pl.estancias.items()):
        if n.startswith(HUMEDAS) and _lados(e):
            alzado(n, max(_lados(e), key=lambda ab: (sum(map(len, huecos_de_pared(pl, *ab))), math.dist(*ab))))
    while falta:
        opciones = [(n, ab) for n, e in pl.estancias.items() for ab in _lados(e) if (n, ab) not in usadas]
        mejor = max(opciones, key=lambda o: (_nota(cubre_alzado(pl, *o), falta), math.dist(*o[1])), default=None)
        if mejor is None or not cubre_alzado(pl, *mejor) & falta:
            break                                        # lo que queda no sale en ninguna pared
        alzado(*mejor)
    # Lo que no sale en ningún alzado (una ventana en un tabique, por ejemplo): más secciones que lo corten, una por
    # letra; si aun así queda algo, lo dice `pendientes` y quien llama lo avisa
    while falta and len(secciones) < len(LETRAS):
        mejor = max((c for c in cand[True] + cand[False] if c not in secciones),
                    key=lambda c: (_nota(c['cubre'], falta), len(c['cubre'])), default=None)
        if mejor is None or not mejor['cubre'] & falta:
            break
        tomar(mejor)
    for i, s in enumerate(secciones):
        s['titulo'] = f"Sección {LETRAS[i]}-{LETRAS[i]}'"
        s['letra'] = LETRAS[i]
        del s['cubre']
    return secciones, alzados


def sin_vista(pl, secciones, alzados):
    """Lo que `pendientes` deja fuera, en palabras («altura de COCINA», «ventana a1b2c3 de BAÑO»), para avisarlo."""
    out = []
    for k, i in sorted(pendientes(pl, secciones, alzados), key=str):
        if k == 'altura':
            out.append(f'altura de {i}')
        else:
            h = (pl.puertas if k == 'puerta' else pl.ventanas)[i]
            out.append(f"{k} {h.get('id', i)}" + (f" de {h['estancia']}" if h.get('estancia') else ''))
    return out
