"""Cuadro de superficies cuando la plantilla lo trae como tabla de AutoCAD (ACAD_TABLE).

AutoCAD dibuja cada tabla con un bloque anónimo (`*T…`) y guarda aparte la rejilla (altos de fila, códigos 141;
anchos de columna, 142). ezdxf no sabe escribir tablas, así que la tabla se pasa a un bloque normal («explotada»):
el título, las cabeceras y las filas de totales se copian tal cual; las filas de estancias de ejemplo se sustituyen
por una fila por estancia (la tabla crece o encoge y sus líneas verticales se estiran), los valores de ejemplo
(«3.19 m2») se borran y el total útil va en la primera fila de totales. Las ventanas de las láminas que enseñan la
tabla se agrandan o se encogen con ella, sin mover su borde de abajo.

Qué columna es la de las estancias y cuál la del área se reconoce por sus cabeceras (`NOMBRES`, `AREAS`); las filas
de ejemplo son las que siguen a las cabeceras con texto en la columna de las estancias, hasta una vacía o de totales.
"""
from __future__ import annotations

import math
import re

from ezdxf import bbox

from cuadro import coma

VALOR = re.compile(r'^\s*-?\d+(?:[.,]\d+)?\s*m(?:2|²)\s*$', re.I)
NOMBRES = ('USO', 'USOS', 'ESTANCIA', 'ESTANCIAS', 'DEPENDENCIA', 'DEPENDENCIAS', 'LOCAL', 'LOCALES')
AREAS = ('PARCIAL', 'SUPERFICIE ÚTIL', 'SUP. ÚTIL', 'S. ÚTIL', 'ÚTIL')
EPS = 1e-4


def _texto(e) -> str:
    return (e.plain_text() if e.dxftype() == 'MTEXT' else e.dxf.text).strip()


def _mover(e, y: float):
    """Lleva el texto `e` a la altura `y` (y su punto de alineación, si es un TEXT alineado)."""
    p = e.dxf.insert
    if e.dxftype() == 'TEXT' and e.dxf.hasattr('align_point'):
        a = e.dxf.align_point
        e.dxf.align_point = (a[0], y + (a[1] - p[1]), a[2])
    e.dxf.insert = (p[0], y, p[2])


def _poner_texto(e, texto: str, y: float):
    if e.dxftype() == 'MTEXT':
        e.text = texto.replace('\\', '\\\\').replace('{', '\\{').replace('}', '\\}')
    else:
        e.dxf.text = texto
    _mover(e, y)


def _rejilla(t):
    """(bordes de las filas de arriba abajo, bordes de las columnas de izquierda a derecha), en el bloque."""
    for sub in t.xtags.subclasses:
        if sub[0].value == 'AcDbTable':
            altos = [x.value for x in sub if x.code == 141]
            anchos = [x.value for x in sub if x.code == 142]
            break
    else:
        return None
    if not altos or not anchos:
        return None
    filas, cols = [0.0], [0.0]
    for h in altos:
        filas.append(filas[-1] - h)
    for w in anchos:
        cols.append(cols[-1] + w)
    return filas, cols


def _propiedades(t) -> dict:
    """Capa, color, tipo de línea y grosor de la tabla: ezdxf no los lee del ACAD_TABLE y las líneas de su bloque
    suelen ir «por bloque», así que el bloque nuevo los necesita para imprimirse igual."""
    codigos = {8: 'layer', 62: 'color', 6: 'linetype', 370: 'lineweight', 420: 'true_color'}
    out = {'layer': t.dxf.get('layer', '0')}
    sub = t.xtags.get_subclass('AcDbEntity') if t.xtags.has_subclass('AcDbEntity') else []
    for x in sub:
        if x.code in codigos:
            out[codigos[x.code]] = x.value
    return out


def _indice(v, bordes, bajando):
    for i in range(len(bordes) - 1):
        a, b = bordes[i], bordes[i + 1]
        if (a + EPS >= v > b + EPS) if bajando else (a - EPS <= v < b - EPS):
            return i
    return None


def _titulo(doc, t) -> str:
    blk = doc.blocks.get(t.dxf.geometry)
    rej = _rejilla(t)
    if blk is None or rej is None:
        return ''
    base = blk.block.dxf.base_point
    return ' '.join(_texto(e) for e in blk.query('TEXT MTEXT')
                    if _indice(e.dxf.insert[1] - base[1], rej[0], True) == 0).upper()


def tablas_superficies(doc, buscar: str | None = None):
    """Tablas del modelo con «SUPERFICI» en el título (si hay `buscar`, también con eso); primero las de «ACTUAL»."""
    out = []
    for t in doc.modelspace().query('ACAD_TABLE'):
        tit = _titulo(doc, t)
        if 'SUPERFICI' in tit and (not buscar or buscar.upper() in tit):
            out.append(t)
    return sorted(out, key=lambda t: 'ACTUAL' not in _titulo(doc, t))


def formato(area: float) -> str:
    """Como los rótulos de las estancias en la planta: «12,00 m²»."""
    return coma(area) + ' m²'


def rellenar_tabla(doc, filas: list[tuple[str, float]], buscar: str | None = None) -> dict | None:
    """Sustituye la tabla de superficies de la plantilla por un bloque con `filas` = [(estancia, área útil m²)].
    Devuelve {'caja': (x0, y0, x1, y1) de la tabla original en el modelo, 'crece': metros que baja su borde de abajo
    (negativo si encoge), 'bloque': nombre del bloque nuevo}; None si no hay tabla o no se reconoce."""
    tablas = tablas_superficies(doc, buscar)
    if not tablas or not filas:
        return None
    t = tablas[0]
    blk = doc.blocks.get(t.dxf.geometry)
    rej = _rejilla(t)
    if blk is None or rej is None:
        return None
    bf, bc = rej
    base = blk.block.dxf.base_point
    textos = []
    for e in blk.query('TEXT MTEXT'):
        x, y = e.dxf.insert[0] - base[0], e.dxf.insert[1] - base[1]
        textos.append((e, _indice(y, bf, True), _indice(x, bc, False), _texto(e)))

    def buscar_cab(lista):
        for nombre in lista:
            for e, r, c, s in textos:
                if r is not None and c is not None and s.upper() == nombre:
                    return r, c
        return None
    cab_n, cab_a = buscar_cab(NOMBRES), buscar_cab(AREAS)
    if not cab_n or not cab_a:
        return None
    col_n, col_a = cab_n[1], cab_a[1]
    nfilas = len(bf) - 1

    def textos_fila(r):
        return [(e, c, s) for e, rr, c, s in textos if rr == r]
    datos = []
    for r in range(max(cab_n[0], cab_a[0]) + 1, nfilas):
        fila = textos_fila(r)
        if any('TOTAL' in s.upper() for _, _, s in fila) or not any(c == col_n and s for _, c, s in fila):
            break
        datos.append(r)
    if not datos:
        return None
    r0, r1 = datos[0], datos[-1]
    yt, yb = bf[r0], bf[r1 + 1]
    alto = bf[r0] - bf[r0 + 1]
    total_fila = next((r for r in range(r1 + 1, nfilas)
                       if any('TOTAL' in s.upper() for _, _, s in textos_fila(r))), None)

    modelo_n = next(e for e, c, s in textos_fila(r0) if c == col_n and s)
    valores_a = [e for r in datos for e, c, s in textos_fila(r) if c == col_a and VALOR.match(s)]
    modelo_a = valores_a[0] if valores_a else None
    centro_a = (bc[col_a] + bc[col_a + 1]) / 2 + base[0]
    modelo_t = None
    if total_fila is not None:
        vals = [e for e, c, s in textos_fila(total_fila) if VALOR.match(s)]
        if vals:
            modelo_t = min(vals, key=lambda e: abs(e.dxf.insert[0] - centro_a))

    nuevo = len(filas) * alto
    crece = nuevo - (yt - yb)

    def f(y):                       # y del bloque (respecto a la base) → y nueva
        if y >= yt - EPS:
            return y
        if y <= yb + EPS:
            return y - crece
        return yt - (yt - y) * nuevo / (yt - yb)

    nombre = 'CUADRO_SUPERFICIES'
    k = 1
    while nombre in doc.blocks:
        k += 1
        nombre = f'CUADRO_SUPERFICIES_{k}'
    nb = doc.blocks.new(nombre, base_point=base)

    for e in blk:
        tipo = e.dxftype()
        if tipo in ('TEXT', 'MTEXT'):
            y = e.dxf.insert[1] - base[1]
            if VALOR.match(_texto(e)) or yb + EPS < y < yt - EPS:
                continue
            c = e.copy()
            _mover(c, f(y) + base[1])
        elif tipo == 'LINE':
            s, d = e.dxf.start, e.dxf.end
            ys, yd = s[1] - base[1], d[1] - base[1]
            if abs(ys - yd) < EPS and yb + EPS < ys < yt - EPS:
                continue                                    # línea entre filas de ejemplo
            c = e.copy()
            c.dxf.start = (s[0], f(ys) + base[1], s[2])
            c.dxf.end = (d[0], f(yd) + base[1], d[2])
        else:
            caja = bbox.extents([e])
            c = e.copy()
            if caja.has_data and caja.extmax.y - base[1] <= yb + EPS:
                c.translate(0, -crece, 0)
        nb.add_entity(c)

    for i, (nom, area) in enumerate(filas):
        top = yt - i * alto + base[1]
        en = modelo_n.copy()
        _poner_texto(en, str(nom), top + (modelo_n.dxf.insert[1] - (yt + base[1])))
        nb.add_entity(en)
        if modelo_a is not None:
            ea = modelo_a.copy()
            ya = modelo_a.dxf.insert[1] - base[1]
            fila_a = _indice(ya, bf, True)
            _poner_texto(ea, formato(area), top + (ya - bf[fila_a]))
        else:                                               # plantilla sin valores de ejemplo: como el nombre
            ea = modelo_n.copy()
            ea.dxf.insert = (modelo_n.dxf.insert[0] + bc[col_a] - bc[col_n], 0, 0)
            _poner_texto(ea, formato(area), top + (modelo_n.dxf.insert[1] - (yt + base[1])))
        nb.add_entity(ea)
    if total_fila is not None:
        total = formato(sum(a for _, a in filas))
        if modelo_t is not None:
            et = modelo_t.copy()
            _poner_texto(et, total, f(modelo_t.dxf.insert[1] - base[1]) + base[1])
        else:
            et = (modelo_a or modelo_n).copy()
            y_t = bf[total_fila] - (bf[total_fila] - bf[total_fila + 1]) / 2
            _poner_texto(et, total, f(y_t) + base[1])
            if modelo_a is None:
                et.dxf.insert = (modelo_n.dxf.insert[0] + bc[col_a] - bc[col_n], et.dxf.insert[1], 0)
        nb.add_entity(et)

    ins = t.dxf.insert
    d = t.dxf.get('horizontal_direction', (1, 0, 0))
    giro = math.degrees(math.atan2(d[1], d[0]))
    msp = doc.modelspace()
    msp.add_blockref(nombre, ins, dxfattribs={**_propiedades(t), 'rotation': giro})
    msp.delete_entity(t)
    caja = (ins[0] + bc[0], ins[1] + bf[-1], ins[0] + bc[-1], ins[1] + bf[0])
    return {'caja': caja, 'crece': crece, 'bloque': nombre}


def ajustar_ventanas(doc, caja, crece: float) -> int:
    """Agranda (o encoge) en `crece` metros hacia abajo del modelo las ventanas que enseñan solo la tabla `caja`,
    con su borde de abajo fijo en el papel: la tabla crece hacia arriba en la lámina. Devuelve cuántas cambia."""
    if abs(crece) < EPS:
        return 0
    x0, y0, x1, y1 = caja
    area = (x1 - x0) * (y1 - y0)
    n = 0
    for lay in doc.layouts:
        if lay.name == 'Model':
            continue
        for v in lay.query('VIEWPORT'):
            ph, pw, vh = v.dxf.height, v.dxf.width, v.dxf.view_height
            if ph <= 0 or pw <= 0 or vh <= 0 or abs(v.dxf.get('view_twist_angle', 0)) > EPS:
                continue
            t, c = v.dxf.view_target_point, v.dxf.view_center_point
            cx, cy = t[0] + c[0], t[1] + c[1]
            vw = vh * pw / ph
            dentro = (cx - vw / 2 <= x0 + EPS and x1 - EPS <= cx + vw / 2
                      and cy - vh / 2 <= y0 + EPS and y1 - EPS <= cy + vh / 2)
            if not dentro or vw * vh > 3 * area:
                continue
            esc = ph / vh
            v.dxf.view_height = vh + crece
            v.dxf.view_center_point = (c[0], c[1] - crece / 2, c[2])
            v.dxf.height = ph + crece * esc
            p = v.dxf.center
            v.dxf.center = (p[0], p[1] + crece * esc / 2, p[2])
            n += 1
    return n
