"""Láminas de estado actual de una vivienda ajustada, dentro de una copia de la plantilla del estudio.

- Planta (láminas de distribución y de cotas, que comparten el modelo): muros y tabiques con su relleno, puertas con
  su abatimiento, ventanas, nombre y superficie útil de cada estancia, cotas interiores y la línea de sección.
- Sección: lo cortado (muros, dinteles, antepechos, suelo y techos, falsos techos) y lo que se ve detrás (paredes y
  sus huecos), con cotas de alturas.
- Alzado interior de una pared: contorno, huecos y cotas.

Los nombres del estudio (capas, estilos, láminas, cajetín) vienen de la configuración (`estudio.leer_config`).
"""
from __future__ import annotations

import math
from pathlib import Path

import ezdxf
from ezdxf import bbox
import numpy as np
import shapely
from shapely.geometry import LineString, MultiPolygon, Polygon, box
from shapely.ops import unary_union

from cuadro import filas_cuadro, textos_cuadro
from cuadro_tabla import ajustar_ventanas, rellenar_tabla
from estudio import _punto_libre, abrir_dxf, leer_config
from vivienda import Vivienda

COTA_MINIMA = 0.30          # paredes más cortas no llevan cota (se leen en las vecinas)
TRAMO_MINIMO = 0.05         # en alzados, un tramo más corto (una puerta a 1 cm de la esquina) es ruido del escaneo
CUMPLE = 0.005              # m: margen (95 %) de una cota que se da por buena (C-015)


# ---------------------------------------------------------------------------------------------------------------
# Geometría de la planta
# ---------------------------------------------------------------------------------------------------------------
def _u(a, b):
    a, b = np.array(a, float), np.array(b, float)
    return (b - a) / np.linalg.norm(b - a)


def _hacia_fuera(estancia: Polygon, a, b):
    """Normal de la pared a-b que sale de la estancia."""
    u = _u(a, b)
    n = np.array([u[1], -u[0]])
    m = (np.array(a) + np.array(b)) / 2
    return n if not estancia.contains(_pt(m + n * 0.02)) else -n


def _pt(v):
    from shapely.geometry import Point
    return Point(float(v[0]), float(v[1]))


class Planta:
    def __init__(self, viv: Vivienda, desplazar=(0.0, 0.0)):
        self.viv = viv
        dx, dy = desplazar
        self.p = {n: (x + dx, y + dy) for n, (x, y) in viv.p.items()}
        self.estancias = viv.poligonos(self.p)
        self.fachada = viv.datos.get('fachada', 0.30)
        self._puertas()
        self._ventanas()
        huecos = [h['poligono'] for h in self.puertas] + [v['poligono'] for v in self.ventanas]
        interiores = [h['poligono'] for h in self.puertas if len(h['todas']) == 2]
        todo = unary_union(list(self.estancias.values()) + interiores)
        exterior = todo.buffer(self.fachada, join_style='mitre', mitre_limit=4.0)
        if isinstance(exterior, MultiPolygon):
            exterior = max(exterior.geoms, key=lambda g: g.area)
        self.exterior = Polygon(exterior.exterior)
        self.macizo = self.exterior.difference(unary_union(list(self.estancias.values()) + huecos))

    def _puertas(self):
        self.puertas = []
        for pu in self.viv.datos['puertas']:
            lados = [[self.p[n] for n in self.viv.jambas[(pu['id'], i)]] for i in range(len(pu['lados']))]
            ests = [self.viv.estancia_de(l['pared'][0]) for l in pu['lados']]
            if '_pares' in pu:
                (a, b), (c, d) = pu['_pares']
                pol = Polygon([self.p[a], self.p[c], self.p[d], self.p[b]])
                grosor = math.dist(self.p[a], self.p[b])
            else:     # puerta a la calle o al rellano: solo se mide por dentro
                j1, j2 = lados[0]
                pared = pu['lados'][0]['pared']
                n = _hacia_fuera(self.estancias[ests[0]], self.p[pared[0]], self.p[pared[1]])
                g = pu.get('grosor', self.fachada)
                pol = Polygon([j1, j2, tuple(np.array(j2) + n * g), tuple(np.array(j1) + n * g)])
                grosor = g
            lado = ests.index(pu['abre']) if pu.get('abre') in ests else 0
            self.puertas.append({'id': pu['id'], 'poligono': pol, 'jambas': lados[lado],
                                 'estancia': ests[lado], 'bisagra': pu.get('bisagra', 0),
                                 'altura': pu.get('altura', 2.03), 'grosor': grosor,
                                 'pared': pu['lados'][lado]['pared'], 'todas': lados, 'ests': ests})

    def _ventanas(self):
        self.ventanas = []
        for v in self.viv.datos['ventanas']:
            a, b = self.p[v['pared'][0]], self.p[v['pared'][1]]
            u = _u(a, b)
            n = _hacia_fuera(self.estancias[v['estancia']], a, b)
            w = [np.array(a) + u * s for s in v['jambas']]
            g = v.get('fachada', self.fachada)
            o = [q + n * g for q in w]
            pol = Polygon([tuple(w[0]), tuple(w[1]), tuple(o[1]), tuple(o[0])])
            self.ventanas.append({**v, 'poligono': pol, 'dentro': w, 'fuera': o, 'normal': n})


# ---------------------------------------------------------------------------------------------------------------
# Dibujo
# ---------------------------------------------------------------------------------------------------------------
def _sin_huecos(geom):
    """Trozos sin huecos de un polígono (franjas verticales entre vértices), para rellenos sólidos en AutoCAD."""
    polys = list(geom.geoms) if hasattr(geom, 'geoms') else [geom]
    out = []
    for poly in polys:
        if poly.is_empty:
            continue
        if not poly.interiors:
            out.append(poly)
            continue
        xs = sorted({round(x, 6) for ring in [poly.exterior, *poly.interiors] for x, _ in ring.coords})
        miny, maxy = poly.bounds[1] - 1, poly.bounds[3] + 1
        for x0, x1 in zip(xs, xs[1:]):
            trozo = poly.intersection(box(x0, miny, x1, maxy))
            for t in (trozo.geoms if hasattr(trozo, 'geoms') else [trozo]):
                if isinstance(t, Polygon) and t.area > 1e-8:
                    out.append(t)
    return out


def _relleno(msp, geom, capa):
    for t in _sin_huecos(geom):
        h = msp.add_hatch(dxfattribs={'layer': capa, 'color': 256})
        h.set_solid_fill(color=256)
        h.paths.add_polyline_path(list(t.exterior.coords)[:-1], is_closed=True)


def _segmentos(geom):
    polys = list(geom.geoms) if hasattr(geom, 'geoms') else [geom]
    for poly in polys:
        for ring in [poly.exterior, *poly.interiors]:
            c = list(ring.coords)
            for a, b in zip(c, c[1:]):
                if math.dist(a, b) > 1e-6:
                    yield a, b


def _cota(msp, conf, p1, p2, sep, texto='<>', donde=None):
    """Cota alineada de p1 a p2, a `sep` (a la izquierda de p1→p2). `donde`: centro del texto, si no va en medio."""
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    if dx < -1e-9 or (abs(dx) <= 1e-9 and dy < 0):
        p1, p2, sep = p2, p1, -sep
    d = msp.add_aligned_dim(p1=p1, p2=p2, distance=sep, dimstyle=conf['estilo_cota'], text=texto,
                            dxfattribs={'layer': conf['capas']['cotas']})
    if donde is not None:
        d.set_location(tuple(map(float, donde)), leader=False)
    d.render()
    return d


# ---------------------------------------------------------------------------------------------------------------
# Colocación de cotas y nombres sin que se pisen
# ---------------------------------------------------------------------------------------------------------------


def _ancho(texto, alto):
    """Ancho de una línea de texto en Arial. En AutoCAD el alto de un texto TrueType es el de las mayúsculas (0,716
    del cuerpo), así que una cifra (0,556 del cuerpo) mide 0,78 altos; se redondea hacia arriba."""
    def letra(ch):
        if ch in ",.;:|!il'":
            return 0.40
        if ch in ' ²':
            return 0.45
        if ch.isupper() or ch in 'mw':
            return 1.20 if ch in 'MWmw' else 1.02
        return 0.82
    return sum(letra(ch) for ch in texto) * alto


def _medidas_cota(msp, conf):
    """(alto del texto, hueco alrededor, punta, lo que la línea de referencia pasa de la de cota) de las cotas, en
    unidades del dibujo, del estilo de la plantilla."""
    ds = msp.doc.dimstyles.get(conf['estilo_cota']) if msp.doc else None
    if ds is None:
        h = conf['altura_texto']
        return h, 0.3 * h, 0.8 * h, 0.5 * h
    esc = ds.dxf.get('dimscale', 1.0) or 1.0
    return (ds.dxf.get('dimtxt', 0.18) * esc, ds.dxf.get('dimgap', 0.09) * esc, ds.dxf.get('dimasz', 0.18) * esc,
            ds.dxf.get('dimexe', 0.18) * esc)


def _cruz(u, v):
    return float(u[0] * v[1] - u[1] * v[0])


def _caja(centro, u, ancho, alto):
    """Rectángulo de `ancho` a lo largo de `u` y `alto` de través, centrado en `centro`."""
    c, u = np.asarray(centro, float), np.asarray(u, float)
    n = np.array([-u[1], u[0]])
    return Polygon([tuple(c + su * u * ancho / 2 + sn * n * alto / 2) for su, sn in ((-1, -1), (1, -1), (1, 1),
                                                                                      (-1, 1))])


def _rejilla(limites, paso):
    x0, y0, x1, y1 = limites
    X, Y = np.meshgrid(np.arange(x0, x1, paso), np.arange(y0, y1, paso), indexing='ij')
    return np.column_stack([X.ravel(), Y.ravel()])


def _cajas(centros, u, ancho, alto):
    """`_caja` para muchos centros a la vez (shapely 2, vectorizado)."""
    u = np.asarray(u, float)
    n = np.array([-u[1], u[0]])
    esquinas = [centros + su * u * ancho / 2 + sn * n * alto / 2 for su, sn in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return shapely.polygons(np.stack(esquinas, axis=1))


def _dentro_de(zona, geoms):
    """Qué geometrías caben enteras en `zona`."""
    if zona.is_empty or not len(geoms):
        return np.zeros(len(geoms), bool)
    shapely.prepare(zona)
    return shapely.contains(zona, geoms)


def _tocan(zona, geoms):
    if zona is None or zona.is_empty or not len(geoms):
        return np.zeros(len(geoms), bool)
    shapely.prepare(zona)
    return shapely.intersects(zona, geoms)


def _paredes_iguales(c1, c2):
    """Dos paredes de una estancia, una frente a otra y con la misma cota escrita: basta con una."""
    if c1['escrito'] != c2['escrito'] or abs(_cruz(c1['u'], c2['u'])) > 0.02:
        return False
    a1, b1 = (float(np.dot(np.asarray(p) - c1['a'], c1['u'])) for p in (c1['a'], c1['b']))
    a2, b2 = sorted(float(np.dot(np.asarray(p) - c1['a'], c1['u'])) for p in (c2['a'], c2['b']))
    solape = min(b1, b2) - max(a1, a2)
    return solape >= 0.5 * min(c1['largo'], c2['largo'])


def _tramos(cortes, total, minimo=TRAMO_MINIMO):
    """Los puntos de una cadena de cotas desde 0, con `total`: sin tramos de menos de `minimo`, que no se leen y son ruido.

    Un corte pegado a 0 o a `total` se quita (los extremos se quedan); de dos cortes pegados, el segundo. Un corte que
    pasa de `total` (un dintel por encima del techo medido) se queda si pasa por `minimo` o más: a menos, es ruido
    entre el escaneo y el láser y no lleva cota.
    """
    fijos = (0.0, float(total))
    puntos = list(fijos)
    for c in sorted(float(c) for c in cortes):
        if all(abs(c - p) >= minimo for p in puntos):
            puntos.append(c)
    return sorted(puntos)


def _escrito(largo, dec=2, sin_ceros=True):
    """Lo que escribe la cota: con los decimales del estilo (`dimdec`) y sin ceros a la derecha si `dimzin` lo pide."""
    t = f'{largo:.{dec}f}'
    if sin_ceros and '.' in t:
        t = t.rstrip('0').rstrip('.')
    return t.replace('.', ',')


def _cotas_planta(pl, conf, msp):
    """Las cotas interiores de cada estancia, con la pared de enfrente que dice lo mismo como alternativa."""
    cotas = []
    ds = msp.doc.dimstyles.get(conf['estilo_cota']) if msp.doc else None
    dec = ds.dxf.get('dimdec', 2) if ds is not None else 2
    ceros = bool((ds.dxf.get('dimzin', 8) if ds is not None else 8) & 8)
    for nom, est in pl.estancias.items():
        pts = list(est.exterior.coords)[:-1]
        propias = []
        for a, b in zip(pts, pts[1:] + pts[:1]):
            largo = math.dist(a, b)
            if largo < COTA_MINIMA:
                continue
            texto = _texto_cota(pl, a, b)
            escrito = ('≈' if texto.startswith('≈') else '') + _escrito(largo, dec, ceros)
            propias.append({'estancia': nom, 'a': np.array(a, float), 'b': np.array(b, float), 'largo': largo,
                            'u': _u(a, b), 'dentro': -_hacia_fuera(est, a, b), 'texto': texto, 'escrito': escrito})
        usadas = set()
        for i, c in enumerate(propias):
            if i in usadas:
                continue
            otras = [j for j in range(i + 1, len(propias)) if j not in usadas and _paredes_iguales(c, propias[j])]
            usadas.update(otras[:1])
            cotas.append([c] + [propias[j] for j in otras[:1]])
    return sorted(cotas, key=lambda g: -g[0]['largo'])


def _referencias(a, u, n, L, sep, exe):
    """Las dos líneas de referencia de una cota: de la pared a la de cota y `exe` más allá (`dimexe`)."""
    return [LineString([tuple(q), tuple(q + n * (sep + exe))]) for q in (a, a + u * L)]


def _propias(a, u, n, L, sep, exe):
    """Las líneas que dibuja una cota: la de cota y sus dos de referencia."""
    return unary_union([LineString([tuple(a + n * sep), tuple(a + u * L + n * sep)])] + _referencias(a, u, n, L, sep, exe))


def _colocar_cota(c, est, sep0, medidas, ocupado, lineas, arcos):
    """Primer sitio de la cota donde su texto no pisa nada: en medio, corrido a lo largo de la línea, con otra
    separación o fuera de las líneas de referencia; sin tocar `arcos` (el giro de las puertas) si no es None. Devuelve
    (separación, centro del texto, caja, línea) o None."""
    h, gap, flecha, exe = medidas
    ancho, alto = _ancho(c['escrito'], h) + 2 * gap, h + 2 * gap
    a, u, n, L = c['a'], c['u'], c['dentro'], c['largo']
    dentro = est.buffer(-0.01)
    for sep in (sep0, 0.6 * sep0, 1.6 * sep0, 0.35 * sep0, 2.2 * sep0):
        linea = LineString([tuple(a + n * sep), tuple(a + u * L + n * sep)])
        if not dentro.contains(_pt(a + u * L / 2 + n * sep)) or _propias(a, u, n, L, sep, exe).intersects(ocupado):
            continue
        libre = L / 2 - ancho / 2 - flecha
        pasos = [0.0] + [s * k for k in np.arange(0.05, max(libre, 0) + 1e-9, 0.05) for s in (1, -1)]
        fuera = ancho / 2 + 1.5 * flecha
        for t in [L / 2 + d for d in pasos] + [L + fuera, -fuera]:
            centro = a + u * t + n * sep
            caja = _caja(centro, u, ancho, alto)
            if (dentro.contains(caja) and not caja.intersects(ocupado) and not caja.intersects(lineas)
                    and (arcos is None or not caja.intersects(arcos))):
                return sep, centro, caja, linea
    return None


def _sitio_fuera(est, ocupado, zona, tam, muros, textos, otras, paso=0.05, radio=2.5, cuantos=1500):
    """Para el nombre de una estancia donde no cabe: el sitio libre más cercano fuera de ella y la línea que lo une a
    ella, mejor si entra por la puerta sin cruzar paredes ni más estancias que aquella donde queda el texto (`otras`:
    las demás estancias). Devuelve (centro, desde, hasta) o None."""
    w, h = tam
    libre = zona.difference(est.buffer(0.05)).difference(ocupado)
    centros = _rejilla(est.buffer(radio).bounds, paso)
    centros = centros[_dentro_de(libre, _cajas(centros, (1.0, 0.0), w, h))]
    if not len(centros):
        return None
    centros = centros[np.argsort(shapely.distance(est, shapely.points(centros)), kind='stable')][:cuantos]
    hondo = est.buffer(-0.08)
    hondo = hondo if not hondo.is_empty else est
    destinos = _rejilla(hondo.bounds, 0.1)
    destinos = destinos[_dentro_de(hondo, shapely.points(destinos))]
    # y junto al borde, por dentro: una llamada corta que no cruza lo que haya dentro (las cotas de la estancia)
    borde = est.buffer(-0.03)
    if not borde.is_empty:
        anillo = max(getattr(borde, 'geoms', [borde]), key=lambda g: g.area).exterior
        destinos = np.vstack([destinos.reshape(-1, 2)] + [np.array(anillo.interpolate(t).coords)
                                                         for t in np.arange(0, anillo.length, 0.05)])
    if not len(destinos):
        destinos = np.array([est.representative_point().coords[0]])
    m, k = len(centros), len(destinos)
    medio = np.array([w / 2, h / 2])
    desde = np.clip(destinos[None, :, :], (centros - medio)[:, None, :], (centros + medio)[:, None, :])  # m × k × 2
    hasta = np.broadcast_to(destinos[None, :, :], desde.shape)
    tramos = shapely.linestrings(np.stack([desde, hasta], axis=2).reshape(m * k, 2, 2))
    malo = _tocan(muros, tramos) | _tocan(textos, tramos)        # puede cruzar líneas de cota, no textos
    cajas = _cajas(centros, (1.0, 0.0), w, h)
    for o in otras:
        ajena = ~_tocan(o, cajas)                                  # el texto no está en esa estancia...
        malo |= (_tocan(o.buffer(-0.02), tramos).reshape(m, k) & ajena[:, None]).ravel()   # ...y la cruza
    malo = malo.reshape(m, k)
    largo = np.linalg.norm(hasta - desde, axis=2)
    filas = np.flatnonzero(~malo.all(axis=1))
    if len(filas):
        f = filas[0]
        c = int(np.argmin(np.where(malo[f], np.inf, largo[f])))
    else:                                                          # no hay camino limpio: el más cercano
        f, c = 0, int(np.argmin(largo[0]))
    return tuple(map(float, centros[f])), tuple(map(float, desde[f, c])), tuple(map(float, hasta[f, c]))


def _nombres(msp, conf, pl, ocupado, barridos, textos, arcos=None, avisos=None):
    """Nombre y superficie de cada estancia en su sitio más despejado. Si no caben, con letra más pequeña, solo el
    nombre (la superficie está en el cuadro), dentro del giro de una puerta sin pisar su arco y, si ni así, fuera de
    la estancia, unido a ella con una línea. Si no hay sitio, va a `avisos`."""
    h = conf['altura_texto']
    muros = unary_union([pl.macizo] + [v['poligono'] for v in pl.ventanas])
    zona = pl.exterior.buffer(3.0).difference(muros.buffer(0.05))
    for nom, est in sorted(pl.estancias.items(), key=lambda e: -e[1].area):
        area = f'{est.area:.2f}'.replace('.', ',')
        hecho = None
        intentos = [[o for o in barridos + [ocupado] if not o.is_empty]]
        if arcos is not None:
            intentos.append([o for o in (arcos, ocupado) if not o.is_empty])
        completo = f'{nom}\\PS. útil: {area} m²'
        textos_nombre = ((completo, 1.0), (nom, 1.0), (completo, 0.8), (nom, 0.8))   # con menos de 0,8 no se lee
        for obst, (texto, esc) in ((o, t) for o in intentos for t in textos_nombre):
            lineas = texto.split('\\P')
            ancho = max(_ancho(t, h * esc) for t in lineas)
            alto = len(lineas) * 1.5 * h * esc
            for rot in (0.0, 90.0):
                tam = (ancho, alto) if rot == 0.0 else (alto, ancho)
                sitio = _sitio_texto(est, obst, tam=tam, solo_si_cabe=True)
                if sitio:
                    hecho = (texto, esc, rot, sitio, tam)
                    break
            if hecho:
                break
        if hecho:
            texto, esc, rot, sitio, tam = hecho
            _texto(msp, conf, texto, sitio, alto=h * esc, rot=rot)
        else:
            tam = (_ancho(nom, h), 1.5 * h)
            fuera = _sitio_fuera(est, ocupado.union(unary_union(barridos)) if barridos else ocupado, zona, tam,
                                 muros, textos, [o for n, o in pl.estancias.items() if n != nom])
            if not fuera:
                if avisos is not None:
                    avisos.append(f'{nom}: sin sitio para el nombre')
                continue
            sitio, desde, hasta = fuera
            _texto(msp, conf, nom, sitio)
            msp.add_line(desde, hasta, dxfattribs={'layer': conf['capas']['textos'], 'color': 256})
            ocupado = ocupado.union(LineString([desde, hasta]).buffer(0.02))    # otro nombre no la pisa
        w, hh = tam
        puesto = box(sitio[0] - w / 2, sitio[1] - hh / 2, sitio[0] + w / 2, sitio[1] + hh / 2)
        ocupado, textos = ocupado.union(puesto), textos.union(puesto)
    return ocupado


def _llamada(c, est, sep0, medidas, ocupado, lineas, zona, muros, radio=1.2, paso=0.05):
    """Para una cota cuyo texto no cabe junto a su línea: la línea, a su separación, y el texto en el hueco libre más
    cercano (en esta estancia, en otra o fuera), unido con una línea de llamada. Devuelve (separación, centro, caja,
    línea) o None."""
    h, gap, _, exe = medidas
    ancho, alto = _ancho(c['escrito'], h) + 2 * gap, h + 2 * gap
    a, u, n, L = c['a'], c['u'], c['dentro'], c['largo']
    dentro = est.buffer(-0.01)
    desp = _rejilla((-radio, -radio, radio + 1e-9, radio + 1e-9), paso)
    dist = np.hypot(desp[:, 0], desp[:, 1])
    desp, dist = desp[dist >= alto], dist[dist >= alto]
    for evitar in (muros, None):                 # mejor si la llamada no cruza una pared
        for sep in (sep0, 0.6 * sep0, 0.35 * sep0, 1.6 * sep0):
            medio = a + u * L / 2 + n * sep      # la llamada sale del medio de la línea de cota
            linea = LineString([tuple(a + n * sep), tuple(a + u * L + n * sep)])
            propias = _propias(a, u, n, L, sep, exe)
            if not dentro.contains(_pt(medio)) or propias.intersects(ocupado):
                continue
            libre = zona.difference(ocupado).difference(lineas).difference(propias.buffer(gap))
            centros = medio + desp
            tramos = shapely.linestrings(np.stack([np.broadcast_to(medio, centros.shape), centros], axis=1))
            bien = _dentro_de(libre, _cajas(centros, u, ancho, alto)) & ~_tocan(ocupado, tramos)
            if evitar is not None:
                bien &= ~_tocan(evitar, tramos)
            if bien.any():
                k = int(np.argmin(np.where(bien, dist, np.inf)))
                return sep, centros[k], _caja(centros[k], u, ancho, alto), linea
    return None


def _cotas_y_nombres(msp, conf, pl, barridos):
    """Cotas interiores y nombres de las estancias, colocados de modo que ningún texto pise otro ni una línea de cota.
    Una cota cuyo texto no cabe junto a su línea lo lleva al lado, con una línea de llamada. Devuelve las que no
    caben de ningún modo (no se dibujan: se avisa), y los nombres que no tienen sitio."""
    medidas = _medidas_cota(msp, conf)
    sep0 = conf['separacion_cota']
    textos, lineas, omitidas, sin_sitio = [], [], [], []
    # las hojas y arcos de las puertas (los barridos llevan 5 cm de holgura)
    arcos = unary_union([b.buffer(-0.05).boundary for b in barridos]).buffer(0.02) if barridos else None

    def ocupado():
        return unary_union(textos) if textos else Polygon()

    def bandas(ancho):
        return unary_union([ln.buffer(ancho) for ln in lineas]) if lineas else Polygon()

    def dibujar(c, sitio, llamada=False):
        sep, centro, caja, linea = sitio
        izq = _cruz(c['u'], c['dentro']) > 0          # la cota va a la izquierda de a→b
        d = _cota(msp, conf, tuple(c['a']), tuple(c['b']), sep if izq else -sep, texto=c['texto'], donde=centro)
        if llamada:
            d.set_location(tuple(map(float, centro)), leader=True)
            d.render()
            # la llamada sale del medio de la línea de cota hacia el texto (ezdxf: dim_line_center → leader1)
            medio = c['a'] + c['u'] * c['largo'] / 2 + c['dentro'] * sep
            lineas.append(LineString([tuple(medio), tuple(centro)]))
        textos.append(caja)
        lineas.append(linea)
        # y sus líneas de referencia, de la pared a la línea de cota y un poco más allá
        lineas.extend(_referencias(c['a'], c['u'], c['dentro'], c['largo'], sep, medidas[3]))

    for grupo in _cotas_planta(pl, conf, msp):
        est = pl.estancias[grupo[0]['estancia']]
        for c in grupo:
            sitio = _colocar_cota(c, est, sep0, medidas, ocupado(), bandas(medidas[1]), arcos)
            if sitio:
                dibujar(c, sitio)
                break
        else:
            sin_sitio.append(grupo[0])
    zona = pl.exterior.buffer(1.5).difference(pl.macizo.buffer(0.02))
    if pl.ventanas:
        zona = zona.difference(unary_union([v['poligono'] for v in pl.ventanas]).buffer(0.02))
    if arcos is not None:
        zona = zona.difference(arcos)
    huecos = unary_union([pl.macizo] + [v['poligono'] for v in pl.ventanas])     # paredes y ventanas
    for c in sin_sitio:
        # sin pisar el giro de una puerta: con llamada; si no, junto a su línea aunque toque la hoja
        est = pl.estancias[c['estancia']]
        sitio = _llamada(c, est, sep0, medidas, ocupado(), bandas(medidas[1]), zona, huecos)
        if sitio:
            dibujar(c, sitio, llamada=True)
        elif sitio := _colocar_cota(c, est, sep0, medidas, ocupado(), bandas(medidas[1]), None):
            dibujar(c, sitio)
        else:
            omitidas.append(f'{c["estancia"]}: cota de {c["escrito"]} m')
    _nombres(msp, conf, pl, unary_union([ocupado(), bandas(medidas[1])]), barridos, ocupado(), arcos, omitidas)
    return omitidas


def _texto_cota(pl, a, b):
    """«≈» delante si la cota no cumple ±5 mm (C-015). Las plantas de un escaneo (`roomplan`) saben el margen de cada
    cota por el ajuste con el láser (`fase1`); sin margen, no se da por buena. Las de una vivienda medida, como hasta
    ahora."""
    if not hasattr(pl, 'margen'):
        return '<>'
    m = pl.margen(a, b)
    return '<>' if m is not None and m <= CUMPLE else '≈<>'


def _sin_redondeo_cero(doc):
    """DIMRND = 0 es «sin redondear» en AutoCAD, pero ezdxf 1.4 redondea entonces la cota al entero (4,19 → «4»), y
    AutoCAD imprime el bloque tal como lo dibuja ezdxf. Se quita el valor, que significa lo mismo."""
    for ds in doc.dimstyles:
        if ds.dxf.hasattr('dimrnd') and not ds.dxf.dimrnd:
            ds.dxf.discard('dimrnd')


def _texto_escaneo(pl):
    """Cota que sale solo del escaneo (huecos, antepechos, dinteles): «≈» en una planta de escaneo (σ 3 cm)."""
    return '≈<>' if hasattr(pl, 'margen') else '<>'


def _texto_altura(pl, estancia):
    """Altura libre: buena si se midió con el láser (`altura:<estancia>`); si no, la del escaneo, con «≈»."""
    if not hasattr(pl, 'margen'):
        return '<>'
    return '<>' if estancia in ((pl._ajuste or {}).get('alturas') or {}) else '≈<>'


def _texto(msp, conf, texto, donde, capa=None, alto=None, rot=0.0):
    mt = msp.add_mtext(texto, dxfattribs={'layer': capa or conf['capas']['textos'], 'style': conf['estilo_texto'],
                                          'char_height': alto or conf['altura_texto'], 'rotation': rot})
    mt.set_location(donde, attachment_point=ezdxf.enums.MTextEntityAlignment.MIDDLE_CENTER)
    return mt


def dibujar_planta(msp, pl: Planta, conf, margenes=None, seccion=None):
    c = conf['capas']
    _relleno(msp, pl.macizo, c['relleno'])
    anillo = pl.exterior.exterior
    for a, b in _segmentos(pl.macizo):
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        capa = c['muro'] if anillo.distance(_pt(m)) <= pl.fachada + 0.03 else c['tabique']
        msp.add_line(a, b, dxfattribs={'layer': capa, 'color': 256})
    # Puertas: hoja abierta a 90° y su recorrido
    for pu in pl.puertas:
        bis = np.array(pu['jambas'][pu['bisagra']])
        otra = np.array(pu['jambas'][1 - pu['bisagra']])
        ancho = float(np.linalg.norm(otra - bis))
        est = pl.estancias[pu['estancia']]
        u = (otra - bis) / ancho
        n = np.array([-u[1], u[0]])
        if not est.contains(_pt(bis + u * ancho / 2 + n * 0.05)):
            n = -n
        fin = bis + n * ancho
        msp.add_line(tuple(bis), tuple(fin), dxfattribs={'layer': c['puertas'], 'color': 256})
        a0 = math.degrees(math.atan2(*(otra - bis)[::-1]))
        a1 = math.degrees(math.atan2(*(fin - bis)[::-1]))
        if (a1 - a0) % 360 > 180:
            a0, a1 = a1, a0
        msp.add_arc(tuple(bis), ancho, a0, a1, dxfattribs={'layer': c['puertas'], 'color': 256})
    # Ventanas: alféizar, carpintería y cara interior
    for v in pl.ventanas:
        w, o, nrm = v['dentro'], v['fuera'], v['normal']
        g = float(np.linalg.norm(o[0] - w[0]))
        for t in (0.0, 0.42, 0.58, 1.0):
            msp.add_line(tuple(w[0] + nrm * g * t), tuple(w[1] + nrm * g * t),
                         dxfattribs={'layer': c['ventanas'], 'color': 256})
    # Nombres, superficies y cotas
    barridos = []        # lo que barre cada hoja: un cuarto de círculo dentro de la estancia hacia la que abre
    for pu in pl.puertas:
        bis = np.array(pu['jambas'][pu['bisagra']])
        otra = np.array(pu['jambas'][1 - pu['bisagra']])
        r = float(np.linalg.norm(otra - bis))
        u = (otra - bis) / r
        n = np.array([-u[1], u[0]])
        if not pl.estancias[pu['estancia']].contains(_pt(bis + u * r / 2 + n * 0.05)):
            n = -n
        arco = [tuple(bis + r * (math.cos(t) * u + math.sin(t) * n)) for t in np.linspace(0, math.pi / 2, 12)]
        barridos.append(Polygon([tuple(bis)] + arco).buffer(0.05))
    omitidas = _cotas_y_nombres(msp, conf, pl, barridos)
    for sec in ([seccion] if isinstance(seccion, dict) else seccion or []):
        (x0, y0), (x1, y1) = sec['linea']
        u = _u((x0, y0), (x1, y1))
        letra = sec.get('letra', 'A')
        for (x, y), rot, s in (((x0, y0), letra, -1), ((x1, y1), letra + "'", 1)):
            q = np.array((x, y)) + u * s * 0.4
            msp.add_line((x, y), tuple(q), dxfattribs={'layer': c['textos'], 'color': 256, 'lineweight': 50})
            _texto(msp, conf, rot, tuple(q + u * s * 0.25), alto=conf['altura_texto'] * 2)
    return omitidas


def rellenar_cuadro(msp, conf, estancias: dict, origen=None):
    """Escribe el cuadro de superficies útiles con las áreas reales de las estancias (y el total).

    `conf['cuadro']` = {'capa': capa de los textos del cuadro, 'origen': [x, y] de la esquina superior izquierda}.
    Los textos que la plantilla traiga ya en esa capa (los valores de ejemplo) se borran antes de escribir.
    Si la plantilla trae el cuadro como tabla de AutoCAD (`cuadro_tabla`), se rellena esa tabla, haya o no `cuadro`
    en la configuración (`cuadro.tabla`, opcional: texto de su título para elegirla).
    Devuelve las filas escritas; sin tabla ni `cuadro` en la configuración no toca nada."""
    cu = conf.get('cuadro') or {}
    vertices = {nom: list(est.exterior.coords) for nom, est in estancias.items()}
    filas = filas_cuadro(vertices)
    hecho = rellenar_tabla(msp.doc, filas, cu.get('tabla'))
    if hecho:
        ajustar_ventanas(msp.doc, hecho['caja'], hecho['crece'])
        return filas
    if not cu:
        return []
    capa = cu['capa']
    for e in list(msp.query('TEXT MTEXT')):
        if e.dxf.layer.lower() == capa.lower():
            msp.delete_entity(e)
    x, y = cu.get('origen') or origen
    alto = conf['altura_texto']
    paso = alto * 2.0
    for i, (nom, val) in enumerate(textos_cuadro(vertices)):
        yy = y - i * paso
        _texto(msp, conf, nom, (x, yy), capa=capa, alto=alto).dxf.attachment_point = 4   # media izquierda
        if val:
            _texto(msp, conf, val, (x + 14 * alto, yy), capa=capa, alto=alto).dxf.attachment_point = 4
    return filas


def _sitio_texto(est: Polygon, obstaculos, paso=0.05, tam=(0.0, 0.0), solo_si_cabe=False):
    """Punto de la estancia donde cabe un texto de tamaño `tam` (ancho, alto, ya girado), lo más lejos posible de
    las paredes, las cotas y los abatimientos de las puertas. Con `solo_si_cabe`, None si no cabe entero."""
    libre = est.buffer(-0.03) if solo_si_cabe else est        # que el nombre no toque las paredes
    libre = libre.difference(unary_union(obstaculos)) if obstaculos else libre
    if libre.is_empty:
        if solo_si_cabe:
            return None
        libre = est
    borde = unary_union([est.exterior] + [o.boundary for o in obstaculos if o.intersects(est)])
    x0, y0, x1, y1 = est.bounds
    w, h = tam
    if w:
        centros = _rejilla(est.bounds, paso)
        cabe = centros[_dentro_de(libre, _cajas(centros, (1.0, 0.0), w, h))]
        if len(cabe):
            return tuple(map(float, cabe[int(np.argmax(shapely.distance(borde, shapely.points(cabe))))]))
        if solo_si_cabe:
            return None
    mejor, dist = None, -1.0
    for x in np.arange(x0, x1, paso):
        for y in np.arange(y0, y1, paso):
            q = _pt((x, y))
            if libre.contains(q):
                d = borde.distance(q)
                if d > dist:
                    mejor, dist = (float(x), float(y)), d
    return mejor or _punto_libre(list(est.exterior.coords)[:-1])


def _intervalos(geom, linea: LineString, origen, u):
    out = []
    g = geom.intersection(linea)
    for s in (g.geoms if hasattr(g, 'geoms') else [g]):
        if s.is_empty or s.length < 1e-6:
            continue
        a, b = list(s.coords)[0], list(s.coords)[-1]
        t0, t1 = sorted([float((np.array(a) - origen) @ u), float((np.array(b) - origen) @ u)])
        out.append((t0, t1))
    return sorted(out)


def _orientar(linea, mirando):
    """Origen, dirección y línea de una sección: de izquierda a derecha de quien mira hacia `mirando`."""
    o, f = np.array(linea[0], float), np.array(linea[1], float)
    m = np.array(mirando, float)
    derecha = np.array([m[1], -m[0]])          # lo que queda a la derecha de quien mira
    if (f - o) @ derecha < 0:
        o, f = f, o
    return o, (f - o) / np.linalg.norm(f - o), LineString([tuple(o), tuple(f)])


def caja_seccion(pl, linea, mirando):
    """(t0, t1, z0, z1) de lo que ocupa la sección dibujada desde su origen: lo cortado, sus cotas, nombres y título."""
    o, u, ls = _orientar(linea, mirando)
    ts = [t for g in (*pl.estancias.values(), pl.macizo) for iv in _intervalos(g, ls, o, u) for t in iv]
    techo = max(e['altura'] for e in pl.viv.datos['estancias'].values())
    return (min(ts) - 0.7, max(ts) + 0.7, -1.0, techo + 0.15) if ts else (0.0, ls.length, -1.0, techo + 0.15)


def caja_alzado(pl, estancia, pared):
    a, b = (np.array(pl.p[n] if isinstance(n, str) else n, float) for n in pared)
    return (-0.15, float(np.linalg.norm(b - a)) + 1.3, -1.5, pl.viv.datos['estancias'][estancia]['altura'] + 0.15)


def dibujar_seccion(msp, pl: Planta, conf, linea, base, mirando):
    """Sección por `linea` (dos puntos de la planta), dibujada con su origen en `base`; `mirando` es el vector
    (en planta) hacia el que se mira."""
    c, cap = conf['capas'], conf['capas_alzado']
    o, u, ls = _orientar(linea, mirando)
    alturas = {n: e['altura'] for n, e in pl.viv.datos['estancias'].items()}
    techo = max(alturas.values())
    bx, by = base

    def P(t, z):
        return (bx + t, by + z)

    def rect(t0, t1, z0, z1, capa_linea, rellenar=True):
        pts = [P(t0, z0), P(t1, z0), P(t1, z1), P(t0, z1)]
        if rellenar:
            h = msp.add_hatch(dxfattribs={'layer': c['relleno'], 'color': 256})
            h.set_solid_fill(color=256)
            h.paths.add_polyline_path(pts, is_closed=True)
        msp.add_lwpolyline(pts, close=True, dxfattribs={'layer': capa_linea, 'color': 256})

    # Lo cortado: muros y tabiques (macizo), huecos de ventana (antepecho y dintel) y de puerta (dintel)
    for t0, t1 in _intervalos(pl.macizo, ls, o, u):
        rect(t0, t1, 0, techo, cap['cortado'])
    for v in pl.ventanas:
        for t0, t1 in _intervalos(v['poligono'], ls, o, u):
            rect(t0, t1, 0, v['antepecho'], cap['cortado'])
            rect(t0, t1, v['dintel'], techo, cap['cortado'])
            tm = (t0 + t1) / 2
            for d in (-0.02, 0.02):
                msp.add_line(P(tm + d, v['antepecho']), P(tm + d, v['dintel']),
                             dxfattribs={'layer': c['ventanas'], 'color': 256})
    for pu in pl.puertas:
        for t0, t1 in _intervalos(pu['poligono'], ls, o, u):
            rect(t0, t1, pu['altura'], techo, cap['cortado'])
    # Puertas cortadas: su altura (C-007: que no quede ninguna medida por obtener), al lado de la estancia más ancha
    tramos = sorted((t0, t1) for est in pl.estancias.values() for t0, t1 in _intervalos(est, ls, o, u))

    def ancho_junto(t, lado):            # lo que mide la estancia cortada que empieza o acaba junto a `t`
        cerca = [b - a for a, b in tramos if (abs(b - t) < 0.4 if lado < 0 else abs(a - t) < 0.4)]
        return max(cerca, default=0.0)

    cotas_puerta = []                    # dónde va cada una: (desde, hasta) a lo largo de la sección
    for pu in pl.puertas:
        for t0, t1 in _intervalos(pu['poligono'], ls, o, u):
            izq = ancho_junto(t0, -1) >= min(1.0, ancho_junto(t1, 1))
            borde, base = (t0, t0 - 0.25) if izq else (t1, t1 + 0.25)
            cotas_puerta.append((min(borde, base) - 0.15, max(borde, base) + 0.15))
            d = msp.add_linear_dim(base=P(base, 0), p1=P(borde, 0), p2=P(borde, pu['altura']), angle=90,
                                   text=_texto_escaneo(pl), dimstyle=conf['estilo_cota'],
                                   dxfattribs={'layer': c['cotas']})
            d.render()
    # Cada estancia cortada: suelo, techo (o falso techo), lo que se ve al fondo, nombre y cota de altura (junto a su
    # borde izquierdo o, si ahí va la de una puerta, junto al derecho; si hay puertas en los dos, en el centro)
    for nom, est in pl.estancias.items():
        for t0, t1 in _intervalos(est, ls, o, u):
            h = alturas[nom]
            msp.add_line(P(t0, 0), P(t1, 0), dxfattribs={'layer': cap['cortado'], 'color': 256})
            msp.add_line(P(t0, h), P(t1, h), dxfattribs={'layer': cap['cortado'], 'color': 256})
            if h < techo - 0.01:
                rect(t0, t1, h, techo, cap['lejos'], rellenar=False)
            _fondo(msp, pl, conf, nom, est, o, u, np.array(mirando, float), t0, t1, h, P)
            _texto(msp, conf, nom, P((t0 + t1) / 2, -0.35))
            m = (t0 + t1) / 2
            for x, b in ((t0 + 0.15, t0 + 0.35), (t1 - 0.15, t1 - 0.35), (m - 0.1, m + 0.1)):
                if not any(a < max(x, b) + 0.05 and min(x, b) - 0.05 < z for a, z in cotas_puerta):
                    break                        # el primer sitio libre: su borde izquierdo, el derecho o el centro
            d = msp.add_linear_dim(base=P(b, 0), p1=P(x, 0), p2=P(x, h), angle=90,
                                   text=_texto_altura(pl, nom), dimstyle=conf['estilo_cota'],
                                   dxfattribs={'layer': c['cotas']})
            d.render()
    # Ventanas cortadas: cotas de antepecho y dintel
    for v in pl.ventanas:
        for t0, t1 in _intervalos(v['poligono'], ls, o, u):
            fuera = t1 + 0.4 if v['normal'] @ u > 0 else t0 - 0.4      # por fuera de la fachada
            borde = t1 if v['normal'] @ u > 0 else t0
            for z0, z1 in ((0, v['antepecho']), (v['antepecho'], v['dintel'])):
                d = msp.add_linear_dim(base=P(fuera, 0), p1=P(borde, z0), p2=P(borde, z1), angle=90,
                                       text=_texto_escaneo(pl), dimstyle=conf['estilo_cota'],
                                       dxfattribs={'layer': c['cotas']})
                d.render()


def _fondo(msp, pl, conf, nom, est, o, u, mirando, t0, t1, h, P):
    """Paredes de la estancia que se ven detrás del corte, con sus puertas y ventanas."""
    cap = conf['capas_alzado']
    pts = list(est.exterior.coords)[:-1]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n = _hacia_fuera(est, a, b)
        if n @ mirando < 0.7:                   # solo las paredes de enfrente
            continue
        ta, tb = sorted([float((np.array(a) - o) @ u), float((np.array(b) - o) @ u)])
        ta, tb = max(ta, t0), min(tb, t1)
        if tb - ta < 0.05:
            continue
        msp.add_lwpolyline([P(ta, 0), P(tb, 0), P(tb, h), P(ta, h)], close=True,
                           dxfattribs={'layer': cap['lejos'], 'color': 256})
        pared = LineString([a, b]).buffer(0.02)
        for pu in pl.puertas:
            for jj in pu['todas']:
                if all(pared.contains(_pt(q)) for q in jj):
                    q0, q1 = sorted(float((np.array(q) - o) @ u) for q in jj)
                    msp.add_lwpolyline([P(q0, 0), P(q1, 0), P(q1, pu['altura']), P(q0, pu['altura'])],
                                       close=False, dxfattribs={'layer': cap['huecos'], 'color': 256})
        for v in pl.ventanas:
            if all(pared.contains(_pt(q)) for q in v['dentro']):
                q0, q1 = sorted(float((q - o) @ u) for q in v['dentro'])
                msp.add_lwpolyline([P(q0, v['antepecho']), P(q1, v['antepecho']), P(q1, v['dintel']),
                                    P(q0, v['dintel'])], close=True,
                                   dxfattribs={'layer': cap['huecos'], 'color': 256})


def dibujar_alzado(msp, pl: Planta, conf, estancia, pared, base):
    """Alzado interior de la pared `pared` (dos esquinas) de `estancia`, visto desde dentro."""
    c, cap = conf['capas'], conf['capas_alzado']
    a, b = (np.array(pl.p[n] if isinstance(n, str) else n, float) for n in pared)
    est = pl.estancias[estancia]
    h = pl.viv.datos['estancias'][estancia]['altura']
    n = _hacia_fuera(est, a, b)
    # Visto desde dentro: la izquierda del que mira es la esquina que queda a su izquierda
    u = (b - a) / np.linalg.norm(b - a)
    if u[0] * n[1] - u[1] * n[0] < 0:
        a, b, u = b, a, -u
    L = float(np.linalg.norm(b - a))
    bx, by = base

    def P(t, z):
        return (bx + t, by + z)

    msp.add_lwpolyline([P(0, 0), P(L, 0), P(L, h), P(0, h)], close=True,
                       dxfattribs={'layer': cap['cortado'], 'color': 256})
    pare = LineString([tuple(a), tuple(b)]).buffer(0.02)
    huecos = []
    for pu in pl.puertas:
        for jj in pu['todas']:
            if all(pare.contains(_pt(q)) for q in jj):
                q0, q1 = sorted(float((np.array(q) - a) @ u) for q in jj)
                huecos.append((q0, q1, 0.0, pu['altura']))
    for v in pl.ventanas:
        if all(pare.contains(_pt(q)) for q in v['dentro']):
            q0, q1 = sorted(float((q - a) @ u) for q in v['dentro'])
            huecos.append((q0, q1, v['antepecho'], v['dintel']))
    for q0, q1, z0, z1 in huecos:
        msp.add_lwpolyline([P(q0, z0), P(q1, z0), P(q1, z1), P(q0, z1)], close=True,
                           dxfattribs={'layer': cap['huecos'], 'color': 256})
    # Cotas: posiciones de los huecos a lo largo, la longitud total y las alturas
    xs = _tramos([q for h_ in huecos for q in h_[:2]], L)
    if len(xs) > 2:                            # las posiciones de los huecos salen del escaneo
        for t0, t1 in zip(xs, xs[1:]):
            d = msp.add_linear_dim(base=P(0, -0.45), p1=P(t0, 0), p2=P(t1, 0), angle=0, text=_texto_escaneo(pl),
                                   dimstyle=conf['estilo_cota'], dxfattribs={'layer': c['cotas']})
            d.render()
    d = msp.add_linear_dim(base=P(0, -0.85), p1=P(0, 0), p2=P(L, 0), angle=0, text=_texto_cota(pl, a, b),
                           dimstyle=conf['estilo_cota'], dxfattribs={'layer': c['cotas']})
    d.render()
    # Las alturas de los huecos, también la que pasa del techo 5 cm o más (el dintel es del escaneo y la altura, del láser)
    zs = _tramos([z for h_ in huecos for z in h_[2:]], h)
    if len(zs) > 2:                            # los tramos de los huecos, del escaneo
        for z0, z1 in zip(zs, zs[1:]):
            d = msp.add_linear_dim(base=P(L + 0.45, 0), p1=P(L, z0), p2=P(L, z1), angle=90, text=_texto_escaneo(pl),
                                   dimstyle=conf['estilo_cota'], dxfattribs={'layer': c['cotas']})
            d.render()
    d = msp.add_linear_dim(base=P(L + (0.85 if len(zs) > 2 else 0.45), 0), p1=P(L, 0), p2=P(L, h), angle=90,
                           text=_texto_altura(pl, estancia), dimstyle=conf['estilo_cota'],
                           dxfattribs={'layer': c['cotas']})
    d.render()


# ---------------------------------------------------------------------------------------------------------------
# Láminas
# ---------------------------------------------------------------------------------------------------------------
def _ventana_principal(doc, nombre):
    lay = doc.layouts.get(nombre)
    vps = [v for v in lay.query('VIEWPORT') if v.dxf.width * v.dxf.height > 0]
    vps = [v for v in vps if not _es_hoja(v)]
    return lay, max(vps, key=lambda v: v.dxf.width * v.dxf.height)


def _es_hoja(v):
    """La ventana de la hoja entera muestra el papel tal cual."""
    cx, cy = _centro(v)
    return (abs(cx - v.dxf.center[0]) < 1e-3 and abs(cy - v.dxf.center[1]) < 1e-3
            and abs(v.dxf.view_height - v.dxf.height) < 1e-3)


def _centro(v):
    t, c = v.dxf.view_target_point, v.dxf.view_center_point
    return t[0] + c[0], t[1] + c[1]


def _encuadrar(v, centro, escala=50):
    """Centra la ventana en `centro` del modelo a 1/escala (papel en centímetros, modelo en metros)."""
    t = v.dxf.view_target_point
    v.dxf.view_center_point = (centro[0] - t[0], centro[1] - t[1], 0)
    v.dxf.view_height = v.dxf.height * escala / 100


def _descongelar(v, capas):
    fuera = {c.lower() for c in capas}
    v.frozen_layers = [c for c in (v.frozen_layers or []) if c.lower() not in fuera]


def _se_imprime(doc, e) -> bool:
    capa = doc.layers.get(e.dxf.layer) if doc.layers.has_entry(e.dxf.layer) else None
    return capa is None or (capa.dxf.get('plot', 1) != 0 and capa.is_on() and not capa.is_frozen())


def _rayas_rotulo(doc, lay, v) -> list[tuple[float, float, float]]:
    """Rayas de rótulo de la plantilla en el papel de la lámina, dentro de la ventana `v`: líneas horizontales
    que se imprimen y miden al menos un cuarto de su ancho (el título va justo debajo, a la izquierda, como el
    «PLANTA» o el «SECCIÓN A-A'» de las plantillas de estudio). [(y, x0, x1)]."""
    cx, cy = v.dxf.center[0], v.dxf.center[1]
    w, h = v.dxf.width, v.dxf.height
    out = []
    for e in lay.query('LINE'):
        a, b = e.dxf.start, e.dxf.end
        if abs(a[1] - b[1]) > 1e-3 or abs(b[0] - a[0]) < w / 4 or not _se_imprime(doc, e):
            continue
        x0, x1 = sorted((a[0], b[0]))
        if cy - h / 2 < a[1] < cy + h / 2 and x0 < cx + w / 2 and x1 > cx - w / 2:
            out.append((a[1], x0, x1))
    return out


def _banda_libre(v, rayas, bajo=1.0, sobre=0.3) -> tuple[float, float]:
    """Franja horizontal más alta de la ventana `v` (y del papel, de abajo arriba) que no pisa ningún rótulo:
    cada raya ocupa `sobre` por encima y `bajo` por debajo (su título)."""
    y0, y1 = v.dxf.center[1] - v.dxf.height / 2, v.dxf.center[1] + v.dxf.height / 2
    ocupado = sorted((y - bajo, y + sobre) for y, _, _ in rayas)
    libres, y = [], y0
    for a, b in ocupado:
        if a > y:
            libres.append((y, min(a, y1)))
        y = max(y, b)
    if y < y1:
        libres.append((y, y1))
    libres = [f for f in libres if f[1] > f[0]]
    return max(libres, key=lambda f: f[1] - f[0]) if libres else (y0, y1)


def _desplazar_a_banda(v, banda):
    """Mueve el encuadre de `v` para que lo que estaba en su centro quede en el centro de `banda` del papel."""
    k = v.dxf.view_height / v.dxf.height                    # modelo por unidad de papel
    off = ((banda[0] + banda[1]) / 2 - v.dxf.center[1]) * k
    c = v.dxf.view_center_point
    v.dxf.view_center_point = (c[0], c[1] - off, c[2])


def _titulos_bajo_rayas(lay, rayas):
    """Textos de la presentación justo debajo del arranque de una raya de rótulo (su título)."""
    out = []
    for e in lay.query('TEXT MTEXT'):
        x, y = e.dxf.insert[0], e.dxf.insert[1]
        if any(abs(x - x0) < 1.0 and ry - 1.0 < y < ry + 0.1 for ry, x0, _ in rayas):
            out.append(e)
    return out


def _ventanas_situacion(lay, principal, centro) -> list:
    """Ventanas de situación de la lámina: las que no son la de la hoja ni la del dibujo y enseñan `centro` (el de la
    planta) del modelo. Las giradas se dejan como están."""
    vps = list(lay.query('VIEWPORT'))
    hoja = next((v for v in vps if v.dxf.get('id', 0) == 1), vps[0] if vps else None)
    out = []
    for v in vps:
        if (v is hoja or v is principal or v.dxf.width <= 0 or v.dxf.height <= 0 or _es_hoja(v)
                or abs(v.dxf.get('view_twist_angle', 0.0)) > 1e-6):
            continue
        k = v.dxf.view_height / v.dxf.height
        vx, vy = _centro(v)
        if abs(centro[0] - vx) <= v.dxf.width * k / 2 and abs(centro[1] - vy) <= v.dxf.view_height / 2:
            out.append(v)
    return out


def _marcas_situacion(doc, lay, principal, centro, marcas) -> None:
    """En la planta pequeña de situación de la lámina, quita la marca de ejemplo de la plantilla (en el papel, encima
    de esa ventana, las líneas abiertas que se imprimen, finas y largas: una raya con sus ganchos; no un recuadro ni
    una flecha de norte) y dibuja, con su capa y su estilo, las de `marcas`: [(p0, p1, hacia, aparte)]
    del modelo, una línea de p0 a p1 con un gancho de 1 mm en cada punta hacia donde se mira. Con `aparte` (cm del
    papel), la línea se separa eso en sentido contrario y se acorta 1 mm por punta: la de un alzado, dentro de la
    estancia, sin confundirse con su pared ni con las de los lados."""
    for v in _ventanas_situacion(lay, principal, centro):
        cx, cy, w, h = v.dxf.center[0], v.dxf.center[1], v.dxf.width, v.dxf.height
        dentro = []
        for e in lay.query('LINE LWPOLYLINE POLYLINE'):
            caja = bbox.extents([e])
            if not caja.has_data or not _se_imprime(doc, e) or (e.dxftype() != 'LINE' and e.is_closed):
                continue
            mx, my = (caja.extmin.x + caja.extmax.x) / 2, (caja.extmin.y + caja.extmax.y) / 2
            ancho, alto = caja.extmax.x - caja.extmin.x, caja.extmax.y - caja.extmin.y
            raya = ((alto <= 0.3 and ancho >= w / 4) or (ancho <= 0.3 and alto >= h / 4))
            if raya and abs(mx - cx) <= w / 2 and abs(my - cy) <= h / 2:
                dentro.append(e)
        estilo = {'layer': '0', 'color': 1}
        if dentro:
            e = dentro[0]
            estilo = {a: e.dxf.get(a) for a in ('layer', 'color', 'linetype', 'lineweight', 'true_color')
                      if e.dxf.hasattr(a)}
            if e.dxftype() == 'LWPOLYLINE' and e.dxf.hasattr('const_width'):
                estilo['const_width'] = e.dxf.const_width
        for e in dentro:
            lay.delete_entity(e)
        k = v.dxf.view_height / h
        vx, vy = _centro(v)

        def papel(q, vx=vx, vy=vy, k=k, cx=cx, cy=cy):
            return (np.array(q[:2], float) - (vx, vy)) / k + (cx, cy)

        caja = box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        for p0, p1, hacia, aparte in marcas:
            g = np.array(hacia[:2], float)
            g = g / np.linalg.norm(g)
            a, b = papel(p0) - aparte * g, papel(p1) - aparte * g
            if aparte and np.linalg.norm(b - a) > 0.4:
                u = (b - a) / np.linalg.norm(b - a)
                a, b = a + 0.1 * u, b - 0.1 * u
            tramo = LineString([tuple(a), tuple(b)]).intersection(caja)
            if tramo.is_empty or tramo.length < 1e-6:
                continue
            a, b = (np.array(c) for c in (tramo.coords[0], tramo.coords[-1]))
            g = 0.1 * g
            lay.add_lwpolyline([tuple(a + g), tuple(a), tuple(b), tuple(b + g)], dxfattribs=estilo)


def _marca_de_vista(pl, clave, vista):
    """(p0, p1, hacia, aparte) de una sección (su línea y hacia donde mira) o de un alzado (su pared, mirándola desde
    2 mm dentro de la estancia)."""
    if clave == 'seccion':
        return vista['linea'][0], vista['linea'][1], vista['mirando'], 0.0
    a, b = (np.array(pl.p[n] if isinstance(n, str) else n, float) for n in vista['pared'])
    return a, b, _hacia_fuera(pl.estancias[vista['estancia']], a, b), 0.2


def _rotulo(lay, conf, clave, texto, rayas=()):
    """Cambia el rótulo de la plantilla (p. ej. «ALZADO NORTE») por el de la lámina: el de `conf['rotulos']`, o si
    no lo hay, el título que la plantilla tenga bajo una raya de rótulo."""
    viejo = conf.get('rotulos', {}).get(clave)
    if not viejo:
        for e in _titulos_bajo_rayas(lay, rayas):
            if e.dxftype() == 'MTEXT':
                e.text = texto.upper()
            else:
                e.dxf.text = texto.upper()
        return
    for e in lay.query('TEXT MTEXT'):
        actual = e.text if e.dxftype() == 'MTEXT' else e.dxf.text
        if actual.strip().upper() == viejo.upper():
            if e.dxftype() == 'MTEXT':
                e.text = texto.upper()
            else:
                e.dxf.text = texto.upper()


def _cajetin(lay, conf, valores):
    for ins in lay.query('INSERT'):
        if ins.dxf.name == conf['cajetin']['bloque']:
            for att in ins.attribs:
                for clave, etiqueta in conf['cajetin']['campos'].items():
                    if att.dxf.tag == etiqueta and clave in valores:
                        att.dxf.text = valores[clave]


def _numerar(lay, conf, k):
    """Número de la lámina `k` (desde 0) de una serie de copias: «EA.03» pasa a «EA.03.1», «EA.03.2»… Solo si el
    estudio ha dicho qué atributo del cajetín es el número (`cajetin.campos.numero`) y la plantilla trae uno."""
    etiqueta = conf['cajetin']['campos'].get('numero')
    if not etiqueta:
        return {}
    for ins in lay.query('INSERT'):
        if ins.dxf.name == conf['cajetin']['bloque']:
            for att in ins.attribs:
                if att.dxf.tag == etiqueta and att.dxf.text.strip():
                    return {'numero': f'{att.dxf.text.strip()}.{k + 1}'}
    return {}


def _copiar_presentacion(doc, nombre, nuevo):
    """Copia la presentación `nombre` (configuración de impresión, ventanas, rótulos y cajetín) como `nuevo`. Antes
    que nada, la ventana de la hoja: AutoCAD toma la primera ventana de una presentación por la del papel. La de la
    original no se copia: es la de `id` 1 o, en una lámina no activa (todas con `id` 0), la primera."""
    src = doc.layouts.get(nombre)
    lay = doc.layouts.new(nuevo)
    no = {'handle', 'owner', 'name', 'block_record_handle', 'taborder'}
    for k, v in src.dxf_layout.dxf.all_existing_dxf_attribs().items():
        if k not in no:
            lay.dxf_layout.dxf.set(k, v)
    lay.reset_main_viewport()
    vps = list(src.query('VIEWPORT'))
    hoja = next((v for v in vps if v.dxf.get('id', 0) == 1), vps[0] if vps else None)
    for e in src:
        if e is not hoja:
            lay.add_entity(e.copy())
    # En AutoCAD, la pestaña justo detrás de la original y de sus copias anteriores, no al final de todas
    orden = [n for n in doc.layouts.names_in_taborder() if n.lower() != 'model' and n != nuevo]
    suyas = [i for i, n in enumerate(orden) if n == nombre or n.startswith(f'{nombre} (')]
    sitio = max(suyas) + 1 if suyas else len(orden)    # si el nombre no casa (mayúsculas), al final, sin fallar
    orden.insert(sitio, nuevo)
    for i, n in enumerate(orden, 1):
        doc.layouts.get(n).dxf_layout.dxf.taborder = i
    return lay


def _repartir(cajas, ancho, alto, hueco=0.8):
    """Reparte las vistas (cajas de ancho × alto) en filas dentro de ancho × alto, en las hojas que hagan falta.
    Devuelve una lista de hojas; cada hoja, una lista de (índice, x, y) con la esquina de arriba a la izquierda de cada
    caja respecto a la de arriba a la izquierda de la hoja."""
    hojas, hoja, x, y, fila = [], [], 0.0, 0.0, 0.0
    for i, (w, h) in enumerate(cajas):
        if hoja and x + w > ancho:                        # fila nueva
            x, y, fila = 0.0, y + fila + hueco, 0.0
        if hoja and y + h > alto:                         # hoja nueva
            hojas.append(hoja)
            hoja, x, y, fila = [], 0.0, 0.0, 0.0
        hoja.append((i, x, y))
        x, fila = x + w + hueco, max(fila, h)
    if hoja:
        hojas.append(hoja)
    return hojas


def laminas(viv: Vivienda, salida, cajetin: dict, seccion, alzado, conf: dict | None = None,
            crear_planta=None, avisos: list | None = None, hojas: list | None = None):
    """Dibuja planta, secciones y alzados en la plantilla y la guarda en `salida` (DXF). `seccion` y `alzado`, uno o
    una lista (`vistas.elegir`): van varios por lámina y, si no caben a 1/50, en copias de la lámina («… (2)»).
    `crear_planta(desplazar)` sustituye a la planta de una vivienda medida (p. ej. la de un escaneo de RoomPlan,
    `roomplan.importar`). En `avisos` se añaden las cotas de la planta que no caben sin pisar otras y las vistas más
    grandes que su lámina; en `hojas`, los nombres de las presentaciones por imprimir, en orden."""
    secciones = [seccion] if isinstance(seccion, dict) else list(seccion)
    alzados = [alzado] if isinstance(alzado, dict) else list(alzado)
    conf = conf or leer_config()
    doc = abrir_dxf(conf['plantilla'])
    _sin_redondeo_cero(doc)
    msp = doc.modelspace()
    L = conf['laminas']
    _, vp_planta = _ventana_principal(doc, L['cotas'])
    cx, cy = _centro(vp_planta)
    if crear_planta:
        pl0 = crear_planta((0.0, 0.0))
        pts = np.array([c for e in pl0.estancias.values() for c in e.exterior.coords])
    else:
        pts = np.array(list(viv.p.values()))
    centro_viv = (pts.min(0) + pts.max(0)) / 2
    d = (cx - centro_viv[0], cy - centro_viv[1])
    pl = crear_planta(d) if crear_planta else Planta(viv, d)
    secciones = [{**s, 'linea': [(x + d[0], y + d[1]) for x, y in s['linea']]} for s in secciones]
    for i, s in enumerate(secciones):                 # las que llegan sin letra ni título (`levantamiento.planos`)
        letra = s.setdefault('letra', 'ABCDEFGH'[i])
        s.setdefault('titulo', f"Sección {letra}-{letra}'")
    alzados = [{'titulo': 'Alzado interior', **a, 'pared': a['pared'] if isinstance(a['pared'][0], str)          # coordenadas: se desplazan
                else [(q[0] + d[0], q[1] + d[1]) for q in a['pared']]} for a in alzados]
    omitidas = dibujar_planta(msp, pl, conf, seccion=secciones)
    if avisos is not None:
        avisos.extend(omitidas)
    pts = np.array([c for e in pl.estancias.values() for c in e.exterior.coords])
    x1, y1 = pts.max(0)
    rellenar_cuadro(msp, conf, pl.estancias, origen=(x1 + 1.0, y1))
    nombres, vista_abajo = [], cy
    for nom in ('distribucion', 'cotas'):
        lay, v = _ventana_principal(doc, L[nom])
        _encuadrar(v, (cx, cy))
        _desplazar_a_banda(v, _banda_libre(v, _rayas_rotulo(doc, lay, v)))   # por encima de «PLANTA»
        vista_abajo = min(vista_abajo, _centro(v)[1] - v.dxf.view_height / 2)
        _cajetin(lay, conf, cajetin)
        nombres.append(L[nom])

    capas_dibujo = list(conf['capas'].values()) + list(conf['capas_alzado'].values())
    alto_planta = max(vp_planta.dxf.height * 0.5, 2 * (cy - pts.min(0)[1]))
    # Las zonas de alzados y secciones, por debajo de la planta y de todo lo que enseñan sus láminas. Cada lámina
    # enseña su ventana entera, no solo la franja donde van las vistas: su zona ocupa todo ese alto.
    arriba = min(cy - alto_planta / 2 - 4.0, vista_abajo - 1.0)
    plural = {'seccion': 'Secciones', 'alzado': 'Alzados interiores'}
    for clave, vistas_ in (('alzado', alzados), ('seccion', secciones)):
        lay0, v0 = _ventana_principal(doc, L[clave])
        rayas = _rayas_rotulo(doc, lay0, v0)               # el rótulo de la plantilla («SECCIÓN A-A'» y su raya)
        banda = _banda_libre(v0, rayas)                    # las vistas, en la franja que no lo pisa
        W, H = v0.dxf.width * 0.5, (banda[1] - banda[0]) * 0.5   # lo que se ve a 1/50 (papel en cm, modelo en m)
        alto_vista = v0.dxf.height * 0.5                   # lo que enseña la ventana entera
        encima = (v0.dxf.center[1] + v0.dxf.height / 2 - banda[1]) * 0.5   # de ella, por encima de la franja
        margen = 1.0                                       # arriba, por el rótulo de la lámina
        if clave == 'seccion':
            cajas = [caja_seccion(pl, s['linea'], s['mirando']) for s in vistas_]
        else:
            cajas = [caja_alzado(pl, a['estancia'], a['pared']) for a in vistas_]
        tam = [(t1 - t0, z1 - z0) for t0, t1, z0, z1 in cajas]
        for (w, h), vista in zip(tam, vistas_):
            if (w > W or h > H - margen) and avisos is not None:
                avisos.append({'vista': vista['titulo'] if 'titulo' in vista else clave, 'no_cabe': True})
        reparto = _repartir(tam, W, H - margen)
        lays = [L[clave]] + [_copiar_presentacion(doc, L[clave], f'{L[clave]} ({k + 1})').name
                             for k in range(1, len(reparto))]
        for k, (hoja, nombre) in enumerate(zip(reparto, lays)):
            zx0, zy1 = cx - W / 2 + k * (W + 5.0), arriba - encima   # esquina de arriba a la izquierda de su zona
            ancho_filas = {}
            for i, x, y in hoja:
                ancho_filas[y] = x + tam[i][0]
            alto_hoja = max(y + tam[i][1] for i, _, y in hoja)
            dy = margen + (H - margen - alto_hoja) / 2                # el bloque, centrado bajo el margen
            for i, x, y in hoja:
                t0, t1, z0, z1 = cajas[i]
                dx = (W - ancho_filas[y]) / 2                          # cada fila, centrada
                base = (zx0 + dx + x - t0, zy1 - dy - y - z1)
                vista = vistas_[i]
                if clave == 'seccion':
                    dibujar_seccion(msp, pl, conf, vista['linea'], base, vista['mirando'])
                else:
                    dibujar_alzado(msp, pl, conf, vista['estancia'], vista['pared'], base)
                if len(hoja) > 1 or not rayas:                         # con una sola, su título es el rótulo
                    _texto(msp, conf, vista.get('titulo', ''), (base[0] + (t0 + t1) / 2, base[1] + z0 + 0.2),
                           alto=conf['altura_texto'] * 2)
            lay, v = _ventana_principal(doc, nombre)
            _encuadrar(v, (zx0 + W / 2, arriba - alto_vista / 2))    # la zona cae justo en la franja
            _descongelar(v, capas_dibujo)
            titulos = [vistas_[i].get('titulo', '') for i, _, _ in hoja]
            rotulo = titulos[0] if len(titulos) == 1 else plural[clave]
            _rotulo(lay, conf, clave, rotulo, rayas)
            _marcas_situacion(doc, lay, v, (cx, cy), [_marca_de_vista(pl, clave, vistas_[i]) for i, _, _ in hoja])
            numero = _numerar(lay, conf, k) if len(lays) > 1 else {}     # «EA.03» repetido en cada copia, no
            _cajetin(lay, conf, {**cajetin, 'subtitulo': rotulo, **numero})
        arriba -= alto_vista + 5.0
        nombres += lays
    if hojas is not None:
        hojas.extend(nombres)

    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(salida)
    return salida
