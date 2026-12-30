"""De un escaneo de Apple RoomPlan (room.json, el que exporta OpenPlan3D Capture) a la planta de Croquis, limpia.

Correcciones automáticas (lo que el escaneo hace mal y un delineante corregiría sin preguntar):
- Gira la casa para que sus paredes queden a escuadra con los ejes, y pone exactamente a escuadra las que se desvían
  menos de 6° (las que se desvían más se respetan: pueden ser de verdad). Por cada una de esas, el iPad pregunta si va
  en diagonal, recta o no existe (`giros`, `_enderezar`): el escaneo hace diagonales falsas (`docs/DISENO.md` › Giro).
- Une los tramos alineados de una misma pared y alarga o recorta los extremos hasta la pared vecina (sin huecos entre
  habitaciones ni zigzags).
- Grosores: los tabiques (pared entre dos estancias) 10 cm centrados; las fachadas (con una estancia a un lado) 30 cm
  hacia fuera. Son supuestos: se confirman con las medidas guiadas (grosor en las puertas y ventanas).
- Estancias: las caras que forman las paredes, con el nombre que da RoomPlan (en castellano) y la altura de sus paredes.
- Puertas, ventanas y pasos: en su pared, con su ancho y alturas; el sentido de apertura es un supuesto (hacia el
  dormitorio, baño o cocina) que se confirma después.

Devuelve una planta con la misma forma que `planos.Planta`, para dibujar las láminas con la plantilla del estudio.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

ESCUADRA = 6.0          # grados: por debajo, la pared se pone a escuadra
ALINEADAS = 0.06        # m: dos tramos paralelos a menos de esto son la misma pared
HUECO = 0.40            # m: huecos entre tramos o hasta la pared vecina que se cierran
TABIQUE = 0.10
FACHADA = 0.30
DIAGONAL, RECTA, NO_HAY = 'En diagonal', 'Recta', 'No hay pared'     # respuestas del iPad a `giro:<id de la pared>`
NOMBRES = {'livingRoom': 'SALÓN', 'kitchen': 'COCINA', 'bathroom': 'BAÑO', 'bedroom': 'DORMITORIO',
           'diningRoom': 'COMEDOR', 'unidentified': 'ESTANCIA'}


def _T(s):
    return np.array(s['transform'], float).reshape(4, 4).T


def leer(ruta):
    return json.loads(Path(ruta).read_text(encoding='utf-8'))


class Pared:
    def __init__(self, a, b, alto, ident):
        self.a, self.b, self.alto, self.ids = np.array(a, float), np.array(b, float), alto, [ident]

    @property
    def u(self):
        d = self.b - self.a
        return d / np.linalg.norm(d)

    @property
    def largo(self):
        return float(np.linalg.norm(self.b - self.a))

    def linea(self):
        return LineString([tuple(self.a), tuple(self.b)])


def _orientacion(r):
    """Ángulo dominante de las paredes (módulo 90°), ponderado por su largo."""
    angs, pesos = [], []
    for w in r['walls']:
        T = _T(w)
        angs.append(math.atan2(-T[2, 0], T[0, 0]) % (math.pi / 2))
        pesos.append(w['dimensions'][0])
    # media circular con periodo 90°; después, otra vez solo con las que van casi a escuadra (una pared torcida no gira
    # la casa entera)
    media = None
    for _ in range(2):
        z = sum(p * complex(math.cos(4 * a), math.sin(4 * a)) for a, p in zip(angs, pesos)
                if media is None or abs((a - media + math.pi / 4) % (math.pi / 2) - math.pi / 4) < math.radians(ESCUADRA))
        if z == 0:
            break
        media = math.atan2(z.imag, z.real) / 4
    return media or 0.0


def _girar(p, ang):
    c, s = math.cos(-ang), math.sin(-ang)
    return np.array([c * p[0] - s * p[1], s * p[0] + c * p[1]])


def importar(r, desplazar=(0.0, 0.0), correcciones=None, nube=None, ajuste=None, giros=None):
    """`giros`: lo que contestó el iPad de cada pared fuera de escuadra (`{id de RoomPlan: RECTA | DIAGONAL | NO_HAY}`;
    si no se da, el de `ajuste['giros']`). Sin respuesta, la pared se queda como la da el escaneo.
    `correcciones`: lo que detecta `detectar.paredes` (huecos y salientes por pared), para aplicarlo solo.
    `nube`: puntos LiDAR en coordenadas de esta planta (x, y, altura sobre el suelo; ver alinear.alinear_a_planta).
    Con ella, cada pared se lleva a la cara real que ve la nube y se añaden sus huecos y pilares (`_con_nube`).
    `ajuste`: lo que da `fase1.ajustar` con las medidas del láser (posición y grosor de cada pared, alturas, fachada y
    covarianzas); sin él, la planta es el escaneo tal cual y ninguna cota se da por buena (`_Planta.margen`)."""
    ang = _orientacion(r)
    suelo = min(_T(f)[1, 3] for f in r['floors']) if r.get('floors') else None
    paredes = {}
    for w in r['walls']:
        T = _T(w); c = T[:3, 3]; u = T[:3, 0]; L, alto = w['dimensions'][0], w['dimensions'][1]
        a = _girar((c - u * L / 2)[[0, 2]] * [1, -1], ang); b = _girar((c + u * L / 2)[[0, 2]] * [1, -1], ang)
        p = Pared(a, b, alto, w['identifier'])
        # A escuadra si se desvía poco
        d = p.b - p.a; t = math.degrees(math.atan2(d[1], d[0])) % 90
        desv = min(t, 90 - t)
        if desv < ESCUADRA:
            m = (p.a + p.b) / 2
            horizontal = abs(d[0]) >= abs(d[1])
            if horizontal:
                p.a, p.b = np.array([m[0] - p.largo / 2, m[1]]), np.array([m[0] + p.largo / 2, m[1]])
            else:
                p.a, p.b = np.array([m[0], m[1] - p.largo / 2]), np.array([m[0], m[1] + p.largo / 2])
        paredes[w['identifier']] = p
        if suelo is None:
            suelo = c[1] - alto / 2
    informe_nube, extras = ([], [])
    if nube is not None:
        informe_nube, extras = _con_nube(r, ang, paredes, nube)
    lista = _unir(list(paredes.values()))
    quitadas = []                                        # las que no existen: ningún puente las vuelve a poner
    if _enderezar(lista, giros if giros is not None else (ajuste or {}).get('giros') or {}, quitadas=quitadas):
        lista = _unir(lista)
    _cerrar(lista)
    lista += _puentes(lista, evitar=quitadas)
    for i, p in enumerate(lista):
        p.indice = i
    if ajuste:
        _mover(lista, ajuste)
    for p in lista:
        p.eje = eje_de(p)
    # Estancias: caras de las paredes (cada pared prolongada 2 cm, para que los cruces no dependan de un redondeo)
    lineas = unary_union([LineString([tuple(p.a - p.u * 0.02), tuple(p.b + p.u * 0.02)]) for p in lista])
    caras = [c for c in polygonize(lineas) if c.area > 0.8]
    secciones = []
    for sc in r.get('sections', []):
        q = _girar(np.array([sc['center'][0], -sc['center'][2]]), ang)
        secciones.append((NOMBRES.get(sc['label'], 'ESTANCIA'), Point(q)))
    # El pasillo y lo que no cierra: lo que queda dentro de la casa entre estancias
    casa = unary_union(caras).buffer(1.2, join_style='mitre').buffer(-1.2, join_style='mitre')
    resto = casa.difference(unary_union(caras).buffer(0.05)).difference(lineas.buffer(0.06))
    for g in (resto.geoms if hasattr(resto, 'geoms') else [resto]):
        if g.area > 1.0:
            caras.append(g.buffer(0.05))
    # Muebles que da RoomPlan: dicen qué es cada estancia mejor que su etiqueta
    muebles = []
    for o in r.get('objects', []):
        cat = next(iter(o['category'].keys()))
        q = _girar(np.array([_T(o)[0, 3], -_T(o)[2, 3]]), ang)
        muebles.append((cat, Point(q)))
    ventanas_pt = [Point(*_girar(np.array([_T(v)[0, 3], -_T(v)[2, 3]]), ang)) for v in r.get('windows', [])]
    POR_MUEBLE = [('bed', 'DORMITORIO'), ('toilet', 'BAÑO'), ('bathtub', 'BAÑO'), ('stove', 'COCINA'),
                  ('oven', 'COCINA'), ('refrigerator', 'COCINA'), ('sofa', 'SALÓN')]
    estancias, cuenta = {}, {}
    for cara in sorted(caras, key=lambda c: -c.area):
        nombre = next((n for n, pt in secciones if cara.buffer(0.05).contains(pt)), None)
        dentro = [c for c, pt in muebles if cara.contains(pt)]
        por_mueble = next((n for m, n in POR_MUEBLE if m in dentro), None)
        if por_mueble and (nombre in (None, 'ESTANCIA') or nombre != por_mueble):
            nombre = por_mueble
        if cara.area < 2.0:
            nombre = 'ARMARIO'
        if nombre is None or nombre == 'ESTANCIA':
            lados = sorted(_lados_rect(cara))
            ancho_medio = cara.area / max(cara.length / 2, 0.1)
            con_ventana = any(cara.exterior.distance(v) < 0.4 for v in ventanas_pt)
            estrecho = ancho_medio < 1.4 or (lados[0] < 1.6 and lados[1] / max(lados[0], 0.1) > 2.2)
            nombre = 'PASILLO' if estrecho and not con_ventana else 'ESTANCIA'
        cuenta[nombre] = cuenta.get(nombre, 0) + 1
        estancias[f'{nombre} {cuenta[nombre]}' if cuenta[nombre] > 1 or nombre in ('DORMITORIO', 'ESTANCIA') else nombre] = cara
    # Numerar bien los que se repiten (DORMITORIO 1, 2…)
    estancias = _renumerar(estancias)
    if ajuste and ajuste.get('puntos'):
        # Con el ajuste, cada estancia conserva el nombre que tenía en el escaneo (el que preguntó el iPad), aunque
        # al moverse las paredes cambie el orden por área o un umbral (ARMARIO, PASILLO)
        nuevo, sueltas = {}, []
        for n, cara in estancias.items():
            viejo = next((v for v, q in ajuste['puntos'].items() if cara.contains(Point(q))), None)
            if viejo and viejo not in nuevo:
                nuevo[viejo] = cara
            else:
                sueltas.append((n, cara))
        for n, cara in sueltas:                # una cara sin punto (nueva tras el ajuste) no se queda un nombre viejo
            k = n
            while k in nuevo or k in ajuste['puntos']:
                k += "'"
            nuevo[k] = cara
        estancias = nuevo
    # Alturas por estancia: la mediana de las paredes que la tocan
    alturas = {}
    for n, cara in estancias.items():
        hs = [p.alto for p in lista if cara.exterior.buffer(0.08).intersects(p.linea())]
        alturas[n] = float(np.median(hs)) if hs else 2.5
    if ajuste:
        alturas.update({n: h for n, h in ajuste.get('alturas', {}).items() if n in alturas})
    pl = _Planta(r, ang, suelo, lista, paredes, estancias, alturas, desplazar,
                 fachada=(ajuste or {}).get('fachada') or FACHADA, ajuste=ajuste)
    if correcciones:
        pl.aplicar(r, ang, correcciones, desplazar)
    pl.informe_nube = informe_nube
    for ex in extras:
        pl.sumar(ex, desplazar)
    return pl


def torcida(p):
    """La pared no va a escuadra con los ejes de la casa."""
    d = p.b - p.a
    return min(abs(d[0]), abs(d[1])) > 1e-6 * max(p.largo, 1e-9)


def _enderezar(lista, giros, toca=0.15, quitadas=None):
    """Aplica lo que contestó el iPad de cada pared torcida (después de `_unir`: cada pared, entera). NO_HAY: se quita.
    RECTA: se pone a escuadra, en el eje más cercano. Si cada extremo llega al extremo de una pared paralela a ella (la
    pared torcida las une), las tres pasan a una sola recta (la media por largo de las dos; el láser la coloca después,
    con el salto entre las dos como duda del escaneo: `salto`) y el siguiente `_unir` las junta; si no, gira sobre el extremo que toca otra pared, o sobre su centro. Dice si ha
    cambiado algo; las que quita, en `quitadas` (para `_puentes`)."""
    cambiado = False
    for p in list(lista):
        resp = next((giros[i] for i in getattr(p, 'ids', []) if i in giros), None)
        if resp not in (RECTA, NO_HAY) or not torcida(p):
            continue
        cambiado = True
        if resp == NO_HAY:
            lista.remove(p)
            if quitadas is not None:
                quitadas.append(p.linea())
            continue
        d = p.b - p.a
        k = 1 if abs(d[0]) >= abs(d[1]) else 0         # la coordenada fija: y si queda horizontal, x si vertical
        otras = [q for q in lista if q is not p]

        def paralela(e):
            cand = [(min(np.linalg.norm(q.a - e), np.linalg.norm(q.b - e)), id(q), q) for q in otras
                    if abs(q.a[k] - q.b[k]) < 1e-6]
            cand = [c for c in cand if c[0] < toca]
            return min(cand)[2] if cand else None

        pa, pb = paralela(p.a), paralela(p.b)
        if pa is not None and pb is not None and pa is not pb:
            c = (pa.a[k] * pa.largo + pb.a[k] * pb.largo) / (pa.largo + pb.largo)
            salto = abs(pa.a[k] - pb.a[k])               # lo que no se sabe de dónde va: el ajuste lo tiene en cuenta
            for q in (pa, pb, p):
                q.a, q.b = q.a.copy(), q.b.copy()
                q.a[k] = q.b[k] = c
                q.salto = max(getattr(q, 'salto', 0.0), salto)
            continue
        da = min((q.linea().distance(Point(*p.a)) for q in otras), default=9.0)
        db = min((q.linea().distance(Point(*p.b)) for q in otras), default=9.0)
        if min(da, db) < toca:                           # gira sobre el extremo que toca otra pared
            fijo = p.a if da <= db else p.b
        else:                                            # sobre su centro
            fijo = (p.a + p.b) / 2
        p.a, p.b = p.a.copy(), p.b.copy()
        p.a[k] = p.b[k] = fijo[k]
        if p.largo < 0.02:
            lista.remove(p)
    return cambiado


def luz(est, eje):
    """El segmento de la luz de una estancia en el eje `eje` (0: x, 1: y): por la mitad de la estancia y de pared a
    pared por dentro, también en una L o una U (el tramo más largo). Devuelve (desde, hasta, otro) o None."""
    x0, y0, x1, y1 = est.bounds
    linea = (LineString([(x0 - 1, (y0 + y1) / 2), (x1 + 1, (y0 + y1) / 2)]) if eje == 0
             else LineString([((x0 + x1) / 2, y0 - 1), ((x0 + x1) / 2, y1 + 1)]))
    corte = est.intersection(linea)
    tramos = [g for g in getattr(corte, 'geoms', [corte]) if g.geom_type == 'LineString' and not g.is_empty
              and est.exterior.distance(g.interpolate(0.5, normalized=True)) > 1e-6]   # no los que van por el borde
    if not tramos:
        return None
    t = max(tramos, key=lambda g: g.length)
    a, b = sorted((t.coords[0][eje], t.coords[-1][eje]))
    return a, b, t.coords[0][1 - eje]


def _con_nube(r, ang, paredes, Q, error_max=0.008, mover_max=0.30):
    """Lleva cada pared de RoomPlan a la cara que ve la nube LiDAR (desplazamiento y giro) y devuelve los huecos y
    pilares encontrados como rectángulos en planta. Vale para cualquier casa: se hace pared a pared, en todas."""
    import detectar
    tipos = {i: p.tipo for p in importar(r).paredes for i in p.ids if i}
    aberturas = {}
    for lista in (r.get('doors', []), r.get('openings', []), r.get('windows', [])):
        for d in lista:
            p = paredes.get(d.get('parentIdentifier'))
            if p is None:
                continue
            c = _girar(_T(d)[:3, 3][[0, 2]] * [1, -1], ang)
            s = float((c - p.a) @ p.u); w = d['dimensions'][0]
            aberturas.setdefault(d['parentIdentifier'], []).append((s - w / 2, s + w / 2))
    techo = float(np.percentile(Q[:, 2], 99))
    informe, extras = [], []
    for ident, p in paredes.items():
        caras = detectar.caras_de_pared(p.a, p.b, Q, aberturas.get(ident, ()), techo)
        caras = {k: v for k, v in caras.items() if v['error_mm'] <= error_max * 1000 and v['ajuste'] >= 6}
        if not caras:
            continue
        a, u, L = p.a.copy(), p.u, p.largo
        n = np.array([-u[1], u[0]])
        f0 = TABIQUE / 2 if tipos.get(ident) == 'tabique' else 0.0
        da, db = [], []
        for lado, c in caras.items():
            da.append(lado * (c['c0'] - f0)); db.append(lado * (c['c0'] + c['c1'] * L - f0))
            for tr in c['tramos']:
                cara = lambda t: a + u * t + n * lado * (c['c0'] + c['c1'] * t)
                q0, q1 = cara(tr['t0']), cara(tr['t1'])
                hacia = -lado if tr['tipo'] == 'hueco' else lado        # hueco: hacia el muro; pilar: hacia dentro
                f = tr['fondo']
                rect = Polygon([tuple(q0 - n * hacia * 0.02), tuple(q1 - n * hacia * 0.02),
                                tuple(q1 + n * hacia * f), tuple(q0 + n * hacia * f)])
                extras.append({'tipo': tr['tipo'], 'poligono': rect, 'alturas': tr['alturas'], 'fondo': f,
                               'ancho': round(tr['t1'] - tr['t0'], 2)})
        da, db = float(np.mean(da)), float(np.mean(db))
        if max(abs(da), abs(db)) > mover_max:
            informe.append({'pared': ident[:6], 'aviso': f'la nube la pone a {max(abs(da), abs(db)):.2f} m: no se mueve'})
            continue
        p.a, p.b = a + n * da, p.b + n * db
        d = p.b - p.a; t = math.degrees(math.atan2(d[1], d[0])) % 90
        if min(t, 90 - t) < ESCUADRA:                                  # otra vez a escuadra
            m = (p.a + p.b) / 2
            if abs(d[0]) >= abs(d[1]):
                p.a, p.b = np.array([p.a[0], m[1]]), np.array([p.b[0], m[1]])
            else:
                p.a, p.b = np.array([m[0], p.a[1]]), np.array([m[0], p.b[1]])
        informe.append({'pared': ident[:6], 'movida_cm': [round(da * 100, 1), round(db * 100, 1)],
                        'lados': len(caras), 'error_mm': max(c['error_mm'] for c in caras.values())})
    return informe, extras


def _lados_rect(pol):
    c = list(pol.minimum_rotated_rectangle.exterior.coords)
    return [math.dist(c[0], c[1]), math.dist(c[1], c[2])]


def _renumerar(est):
    base = {}
    for n in est:
        b = n.rsplit(' ', 1)[0] if n.rsplit(' ', 1)[-1].isdigit() else n
        base.setdefault(b, []).append(n)
    out = {}
    for b, ns in base.items():
        for i, n in enumerate(ns, 1):
            out[b if len(ns) == 1 else f'{b} {i}'] = est[n]
    return out


def _unir(lista):
    """Une tramos colineales (misma recta, huecos pequeños)."""
    cambiado = True
    while cambiado:
        cambiado = False
        for i in range(len(lista)):
            for j in range(i + 1, len(lista)):
                p, q = lista[i], lista[j]
                if abs(p.u @ q.u) < math.cos(math.radians(2)):
                    continue
                n = np.array([-p.u[1], p.u[0]])
                if abs((q.a - p.a) @ n) > ALINEADAS or abs((q.b - p.a) @ n) > ALINEADAS:
                    continue
                t = sorted([0.0, p.largo, float((q.a - p.a) @ p.u), float((q.b - p.a) @ p.u)])
                tp = sorted([0.0, p.largo]); tq = sorted([float((q.a - p.a) @ p.u), float((q.b - p.a) @ p.u)])
                hueco = max(tq[0] - tp[1], tp[0] - tq[1])
                if hueco > HUECO:
                    continue
                nueva = Pared(p.a + p.u * t[0], p.a + p.u * t[-1], max(p.alto, q.alto), None)
                nueva.ids = p.ids + q.ids
                nueva.salto = max(getattr(p, 'salto', 0.0), getattr(q, 'salto', 0.0))
                lista[i] = nueva
                del lista[j]
                cambiado = True
                break
            if cambiado:
                break
    return lista


def _cerrar(lista):
    """Alarga o recorta cada extremo suelto hasta cruzar la pared más cercana (a menos de HUECO), sin dejar paredes
    de largo nulo."""
    for p in lista:
        for extremo in ('a', 'b'):
            e = getattr(p, extremo)
            otro = p.b if extremo == 'a' else p.a
            sentido = (e - otro) / np.linalg.norm(e - otro)          # hacia fuera por este extremo
            mejor = None
            for q in lista:
                if q is p:
                    continue
                den = sentido[0] * q.u[1] - sentido[1] * q.u[0]
                if abs(den) < math.sin(math.radians(20)):            # casi paralelas: no se cortan
                    continue
                w = q.a - e
                s = (w[0] * q.u[1] - w[1] * q.u[0]) / den           # e + sentido·s está sobre la recta de q
                x = e + sentido * s
                t = float((x - q.a) @ q.u)                           # posición sobre q
                if abs(s) <= HUECO and -HUECO <= t <= q.largo + HUECO:
                    if np.linalg.norm(x - otro) < 0.2:
                        continue
                    if mejor is None or abs(s) < abs(mejor[0]):
                        mejor = (s, x)
            if mejor is not None:
                setattr(p, extremo, mejor[1])


def _puentes(lista, maximo=0.6, evitar=(), cerca=0.15):
    """Extremos sueltos (que no tocan otra pared) cerca de otro extremo suelto: se unen con un tramo nuevo. No donde
    había una pared que el iPad dijo que no existe (`evitar`: sus líneas)."""
    def suelto(e, p):
        return all(q is p or q.linea().distance(Point(*e)) > 0.03 for q in lista)
    sueltos = [(e, p) for p in lista for e in (p.a, p.b) if suelto(e, p)]
    nuevos, usados = [], set()
    for i, (e, p) in enumerate(sueltos):
        if i in usados:
            continue
        cand = [(np.linalg.norm(e - f), j) for j, (f, q) in enumerate(sueltos) if j != i and j not in usados and q is not p
                and not any(g.distance(Point(*e)) < cerca and g.distance(Point(*f)) < cerca for g in evitar)]
        if not cand:
            continue
        dist, j = min(cand)
        if dist <= maximo:
            nuevo = Pared(e, sueltos[j][0], p.alto, None)
            nuevo.ids = []
            nuevos.append(nuevo)
            usados.update({i, j})
    return nuevos


class _Planta:
    """Misma forma que planos.Planta (estancias, puertas, ventanas, macizo, exterior, p, viv)."""

    def __init__(self, r, ang, suelo, paredes, por_id, estancias, alturas, desplazar, fachada=FACHADA, ajuste=None):
        dx, dy = desplazar
        self._ajuste = ajuste
        mover = lambda v: np.array([v[0] + dx, v[1] + dy])
        for p in paredes:
            p.a, p.b = mover(p.a), mover(p.b)
        self.estancias = {n: Polygon([(x + dx, y + dy) for x, y in c.exterior.coords]) for n, c in estancias.items()}
        self.fachada = fachada
        self.paredes = paredes
        union = unary_union(list(self.estancias.values()))
        # Tipo de cada pared: tabique si tiene estancia a los dos lados; si no, fachada (grosor hacia fuera)
        macizo = []
        for p in paredes:
            n = np.array([-p.u[1], p.u[0]]); m = (p.a + p.b) / 2
            izq = union.contains(Point(*(m + n * 0.15))); der = union.contains(Point(*(m - n * 0.15)))
            if izq and der:
                macizo.append(p.linea().buffer(_grosor(p) / 2, cap_style='flat'))
                p.tipo = 'tabique'
            else:
                lado = -1 if izq else 1               # hacia fuera
                macizo.append(p.linea().buffer(fachada * lado, single_sided=True, cap_style='flat'))
                p.tipo = 'fachada'
                p.fuera = n * lado
        macizo_bruto = unary_union(macizo).buffer(0.02, join_style='mitre').buffer(-0.02, join_style='mitre')
        # Estancias a cara interior (quitando el grueso de las paredes)
        self.estancias = {n: _mayor(c.difference(macizo_bruto)) for n, c in self.estancias.items()}
        self.puertas, self.ventanas, huecos = [], [], []
        idx = {i: p for p in paredes for i in p.ids}
        for tipo, lista in (('puerta', r.get('doors', [])), ('paso', r.get('openings', []))):
            for d in lista:
                p = idx.get(d.get('parentIdentifier'))
                if p is None:
                    continue
                c = mover(_girar(_T(d)[:3, 3][[0, 2]] * [1, -1], ang))
                s = float((c - p.a) @ p.u); w = d['dimensions'][0]
                j1, j2 = p.a + p.u * (s - w / 2), p.a + p.u * (s + w / 2)
                g = _grosor(p) if p.tipo == 'tabique' else fachada
                pol = LineString([tuple(j1), tuple(j2)]).buffer(g + 0.02, cap_style='flat')
                huecos.append(pol)
                if tipo == 'paso' or w > 1.25:       # más ancho que una puerta: armario o paso, sin hoja
                    continue
                n = np.array([-p.u[1], p.u[0]])
                lados = [(nom, est) for nom, est in self.estancias.items() if est.distance(LineString([tuple(j1), tuple(j2)])) < 0.25]
                abre = _hacia_donde(lados, c, n)
                sgn = 1 if abre and abre[1].contains(Point(*(c + n * 0.3))) else -1
                off = n * sgn * (g / 2 if p.tipo == 'tabique' else 0.0)
                self.puertas.append({'id': d['identifier'][:6], 'poligono': pol, 'jambas': [tuple(j1 + off), tuple(j2 + off)],
                                     'estancia': abre[0] if abre else (lados[0][0] if lados else None), 'bisagra': 0,
                                     'altura': d['dimensions'][1], 'grosor': g, 'todas': [[tuple(j1 + off), tuple(j2 + off)]],
                                     'supuesto': True, 'pared': p.indice})
        for v in r.get('windows', []):
            p = idx.get(v.get('parentIdentifier'))
            if p is None:
                continue
            c = mover(_girar(_T(v)[:3, 3][[0, 2]] * [1, -1], ang))
            s = float((c - p.a) @ p.u); w, h = v['dimensions'][0], v['dimensions'][1]
            j = [p.a + p.u * (s - w / 2), p.a + p.u * (s + w / 2)]
            fuera = getattr(p, 'fuera', np.array([-p.u[1], p.u[0]]))
            o = [q + fuera * fachada for q in j]
            pol = Polygon([tuple(j[0]), tuple(j[1]), tuple(o[1]), tuple(o[0])])
            huecos.append(pol.buffer(0.01))
            y = _T(v)[1, 3]
            est = min(self.estancias, key=lambda n: self.estancias[n].distance(Point(*c)))
            self.ventanas.append({'id': v['identifier'][:6], 'estancia': est, 'poligono': pol, 'dentro': j, 'fuera': o,
                                  'normal': fuera, 'antepecho': round(y - h / 2 - suelo, 3), 'dintel': round(y + h / 2 - suelo, 3),
                                  'fachada': fachada})
        self.macizo = macizo_bruto.difference(unary_union(huecos)) if huecos else macizo_bruto
        self.exterior = Polygon(unary_union(list(self.estancias.values()) + [macizo_bruto]).buffer(0.01).exterior)
        self.p = {}
        self.viv = type('V', (), {'datos': {'estancias': {n: {'altura': round(alturas[n], 3)} for n in self.estancias}}})()

    def aplicar(self, r, ang, correcciones, desplazar):
        """Huecos: se suman a la estancia de al lado (entrando en el muro); salientes (pilares): se restan."""
        from shapely.geometry import Polygon as Pol
        dx, dy = desplazar
        por_id = {w['identifier']: w for w in r['walls']}
        self.aplicadas = []
        for c in correcciones:
            w = por_id.get(c['pared'])
            if not w or not c.get('tramos'):
                continue
            T = _T(w); centro = T[:3, 3]; u = T[:3, 0]; L = w['dimensions'][0]
            a3 = centro - u * L / 2
            for tr in c['tramos']:
                p1 = _girar((a3 + u * tr['desde'])[[0, 2]] * [1, -1], ang) + [dx, dy]
                p2 = _girar((a3 + u * (tr['desde'] + tr['ancho']))[[0, 2]] * [1, -1], ang) + [dx, dy]
                d = p2 - p1; d = d / np.linalg.norm(d); n = np.array([-d[1], d[0]])
                m = (p1 + p2) / 2
                est = min(self.estancias.items(), key=lambda kv: kv[1].distance(Point(*m)))
                dentro = n if est[1].contains(Point(*(m + n * 0.15))) else -n
                f = tr['fondo']
                if tr['tipo'] == 'hueco':        # hacia fuera de la estancia, dentro del muro
                    rect = Pol([tuple(p1 + dentro * 0.06), tuple(p2 + dentro * 0.06), tuple(p2 - dentro * (0.06 + f)),
                                tuple(p1 - dentro * (0.06 + f))])
                    self.estancias[est[0]] = _mayor(est[1].union(rect.buffer(0)))
                    self.macizo = self.macizo.difference(rect)
                else:                            # pilar o saliente: hacia dentro de la estancia
                    rect = Pol([tuple(p1 - dentro * 0.06), tuple(p2 - dentro * 0.06), tuple(p2 + dentro * f),
                                tuple(p1 + dentro * f)])
                    self.estancias[est[0]] = _mayor(est[1].difference(rect))
                    self.macizo = self.macizo.union(rect)
                self.aplicadas.append({'estancia': est[0], **tr})

    def sumar(self, ex, desplazar):
        """Un hueco (se suma a la estancia de al lado, entrando en el muro) o un pilar (se resta y pasa a macizo)."""
        from shapely.affinity import translate
        rect = translate(ex['poligono'], *desplazar).buffer(0)
        m = rect.centroid
        nom = min(self.estancias, key=lambda k: self.estancias[k].distance(m))
        if ex['tipo'] == 'hueco':
            self.estancias[nom] = _mayor(self.estancias[nom].union(rect).buffer(0.002, join_style='mitre').buffer(-0.002, join_style='mitre'))
            self.macizo = self.macizo.difference(rect)
        else:
            self.estancias[nom] = _mayor(self.estancias[nom].difference(rect))
            self.macizo = self.macizo.union(rect)
        self.exterior = Polygon(unary_union(list(self.estancias.values()) + [self.macizo]).buffer(0.01).exterior)
        self.aplicadas = getattr(self, 'aplicadas', []) + [{'estancia': nom, **{k: v for k, v in ex.items() if k != 'poligono'}}]

    def resumen(self):
        return {n: (round(c.area, 2)) for n, c in self.estancias.items()}

    def _cara(self, punto, eje, otro):
        """La cara de pared perpendicular a `eje` (0: x, 1: y) en `punto`: [(incógnita, coeficiente)] o None."""
        mejor, dmin = None, 0.01
        for p in self.paredes:
            if getattr(p, 'eje', None) != eje:
                continue
            lo, hi = sorted((p.a[1 - eje], p.b[1 - eje]))
            if not lo - 0.15 <= otro <= hi + 0.15:
                continue
            for s in ((0,) if p.tipo == 'fachada' else (+1, -1)):
                dist = abs(p.a[eje] + s * _grosor(p) / 2 - punto)
                if dist < dmin:                # la más cercana, no la primera
                    mejor, dmin = [(('pos', p.indice), 1.0)] + ([(('grosor', p.indice), s / 2)] if s else []), dist
        return mejor

    def margen(self, a, b):
        """Margen (95 %) de la distancia entre dos esquinas de estancia a lo largo de un eje, de las covarianzas del
        ajuste; None si no se sabe (sin ajuste, pared que no va a escuadra o esquina que no está en una cara)."""
        aj = self._ajuste
        if not aj:
            return None
        d = np.subtract(b, a)
        if abs(d[0]) < 1e-6:
            eje = 1
        elif abs(d[1]) < 1e-6:
            eje = 0
        else:
            return None
        ca, cb = self._cara(a[eje], eje, a[1 - eje]), self._cara(b[eje], eje, b[1 - eje])
        if ca is None or cb is None:
            return None
        cov = aj['cov'][eje]
        coef = {}
        for k, v in cb:
            coef[k] = coef.get(k, 0.0) + v
        for k, v in ca:
            coef[k] = coef.get(k, 0.0) - v
        idx = cov['indices']
        if any(k not in idx for k in coef):
            return None
        c = np.zeros(len(idx))
        for k, v in coef.items():
            c[idx[k]] += v
        return float(1.96 * math.sqrt(max(c @ np.asarray(cov['C']) @ c, 0.0)))


def _grosor(p):
    return getattr(p, 'grosor', TABIQUE)


def eje_de(p):
    """0 si la pared es vertical en planta (se mueve en x), 1 si es horizontal, None si no va a escuadra."""
    d = p.b - p.a
    if abs(d[0]) < 1e-6:
        return 0
    if abs(d[1]) < 1e-6:
        return 1
    return None


def _mover(lista, ajuste):
    """Lleva cada pared a escuadra a la posición ajustada, y los extremos de las que acaban en ella, detrás."""
    viejas = [(p.a.copy(), p.b.copy()) for p in lista]
    nuevas = [[p.a.copy(), p.b.copy()] for p in lista]
    for i, p in enumerate(lista):
        aj = ajuste['paredes'].get(i)
        e = eje_de(p)
        if aj is None or e is None:
            continue
        delta = aj['pos'] - viejas[i][0][e]
        nuevas[i][0][e] += delta; nuevas[i][1][e] += delta
        lo, hi = sorted((viejas[i][0][1 - e], viejas[i][1][1 - e]))
        for j, q in enumerate(lista):
            if j == i:
                continue
            for k in (0, 1):
                v = viejas[j][k]
                if abs(v[e] - viejas[i][0][e]) < 0.03 and lo - 0.03 <= v[1 - e] <= hi + 0.03:
                    nuevas[j][k][e] = viejas[j][k][e] + delta
    for i, p in enumerate(lista):
        p.a, p.b = nuevas[i]
        aj = ajuste['paredes'].get(i)
        if aj and aj.get('grosor'):
            p.grosor = aj['grosor']


def _mayor(g):
    if hasattr(g, 'geoms'):
        return max(g.geoms, key=lambda x: x.area)
    return g


def _hacia_donde(lados, c, n):
    """Supuesto del sentido de apertura: hacia el dormitorio, baño o cocina; si no, hacia la estancia más pequeña."""
    if not lados:
        return None
    prioridad = ('BAÑO', 'DORMITORIO', 'COCINA')
    for pref in prioridad:
        for nom, est in lados:
            if nom.startswith(pref):
                return nom, est
    return min(lados, key=lambda t: t[1].area)
