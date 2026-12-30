"""En la planta, ningún texto (cotas y nombres) pisa otro, ni una pared, ni una línea de otra cota o de una llamada,
también donde se amontonan: una franja estrecha entre dos líneas de cota y un armario donde no cabe su nombre (casa del
21-11, pasillo y armario), una estancia en L y un hueco donde la cota lleva el texto fuera, con llamada."""
import math
from types import SimpleNamespace

import pytest

pytest.importorskip('shapely', reason='las láminas necesitan shapely (ver requirements-ci.txt)')
ezdxf = pytest.importorskip('ezdxf')

from shapely.geometry import LineString, Polygon, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

import planos  # noqa: E402

CONF = {'altura_texto': 0.1, 'separacion_cota': 0.35, 'estilo_cota': 'Cotas', 'estilo_texto': 'Textos',
        'capas': {'cotas': 'Cotas', 'textos': 'Textos'}}
# Caras interiores (m): una sala de 3 × 3, a su lado una franja de 0,90 y encima un armario de 0,60 × 0,80
ESTANCIAS = {'SALA': box(0, 0, 3, 3), 'FRANJA': box(3.1, 0, 4.0, 1.5), 'ARMARIO': box(3.1, 1.6, 3.7, 2.4)}


# Otra planta: un salón en L y, en su esquina, un hueco de 0,25 × 0,32 donde el texto de su cota no cabe
EN_L = {'SALÓN': Polygon([(0, 0), (4, 0), (4, 1), (1, 1), (1, 3), (0, 3)]), 'HUECO': box(1.1, 1.1, 1.35, 1.42),
        'DORMITORIO': box(1.5, 1.1, 4.0, 3.0)}


def _planta(estancias=ESTANCIAS):
    exterior = unary_union(list(estancias.values())).envelope.buffer(0.3, join_style='mitre')
    macizo = exterior.difference(unary_union(list(estancias.values())))
    return SimpleNamespace(estancias=estancias, exterior=exterior, macizo=macizo, ventanas=[])


def _dibujar(estancias=ESTANCIAS):
    doc = ezdxf.new('R2018', setup=True)
    doc.styles.add('Textos', font='arial.ttf')
    doc.dimstyles.new('Cotas', dxfattribs={'dimtxt': 0.1, 'dimasz': 0.08, 'dimexe': 0.05, 'dimexo': 0.05,
                                           'dimgap': 0.03, 'dimdec': 2, 'dimtxsty': 'Textos'})
    msp = doc.modelspace()
    omitidas = planos._cotas_y_nombres(msp, CONF, _planta(estancias), barridos=[])
    return doc, msp, omitidas


def _cajas(doc, msp):
    """Caja de cada texto dibujado (cotas y nombres), un poco encogida para no contar los roces."""
    cajas = []
    for i, d in enumerate(msp.query('DIMENSION')):
        for e in doc.blocks.get(d.dxf.geometry):
            if e.dxftype() == 'MTEXT':
                ang = math.radians(e.dxf.get('rotation', 0.0))
                h = e.dxf.char_height
                cajas.append((e.plain_text(), planos._caja(e.dxf.insert.vec2, (math.cos(ang), math.sin(ang)),
                                                           planos._ancho(e.plain_text(), h) * 0.95, h * 0.95), i))
    for e in msp.query('MTEXT'):
        ang = math.radians(e.dxf.get('rotation', 0.0))
        h = e.dxf.char_height
        lineas = e.plain_text().split('\n')
        ancho = max(planos._ancho(t, h) for t in lineas)
        cajas.append((e.plain_text(), planos._caja(e.dxf.insert.vec2, (math.cos(ang), math.sin(ang)), ancho * 0.95,
                                                   len(lineas) * h * 1.2), None))
    return cajas


def _lineas(doc, msp):
    """Las líneas dibujadas: (de qué cota, línea); las de cota, referencia y llamada de cada cota (en su bloque) y las
    llamadas de los nombres (None)."""
    out = []
    for i, d in enumerate(msp.query('DIMENSION')):
        out += [(i, LineString([e.dxf.start.vec2, e.dxf.end.vec2])) for e in doc.blocks.get(d.dxf.geometry)
                if e.dxftype() == 'LINE']
    return out + [(None, LineString([e.dxf.start.vec2, e.dxf.end.vec2])) for e in msp.query('LINE')]


@pytest.mark.parametrize('estancias', [ESTANCIAS, EN_L], ids=['franja-y-armario', 'en-L'])
def test_ningun_texto_pisa_otro_ni_una_pared_ni_una_linea_ajena(estancias):
    doc, msp, omitidas = _dibujar(estancias)
    assert omitidas == []
    cajas = _cajas(doc, msp)
    macizo = _planta(estancias).macizo
    for i, (t1, c1, _) in enumerate(cajas):
        assert not c1.intersects(macizo.buffer(-0.005)), f'«{t1}» pisa una pared'
        for t2, c2, _ in cajas[i + 1:]:
            assert not c1.intersects(c2), f'«{t1}» pisa «{t2}»'
    # Ni una línea de otra cota (de cota, de referencia o de llamada) ni la llamada de un nombre; la suya sí la toca
    for t, c, propia in cajas:
        for de, ln in _lineas(doc, msp):
            if de is None or de != propia:
                assert not c.intersects(ln), f'«{t}» pisa una línea de {"otra cota" if de is not None else "llamada"}'


def test_la_cota_que_no_cabe_lleva_el_texto_fuera_con_llamada():
    doc, msp, _ = _dibujar(EN_L)
    hueco = EN_L['HUECO']
    fuera = []
    for d in msp.query('DIMENSION'):
        p1, p2 = d.dxf.defpoint2.vec2, d.dxf.defpoint3.vec2
        if hueco.buffer(0.01).contains(planos._pt(p1)) and hueco.buffer(0.01).contains(planos._pt(p2)):
            texto = next(e for e in doc.blocks.get(d.dxf.geometry) if e.dxftype() == 'MTEXT')
            if not hueco.contains(planos._pt(texto.dxf.insert.vec2)):
                fuera.append(d)
    assert fuera, 'ninguna cota del hueco lleva el texto fuera'
    for d in fuera:                                # con su llamada: más líneas que la de cota y las dos de referencia
        assert sum(e.dxftype() == 'LINE' for e in doc.blocks.get(d.dxf.geometry)) > 3



def test_todas_las_paredes_tienen_cota_salvo_la_de_enfrente_igual():
    doc, msp, _ = _dibujar()
    # Rectángulos: basta una cota por pareja de paredes enfrentadas e iguales (dos por estancia)
    assert len(msp.query('DIMENSION')) == 2 * len(ESTANCIAS)
    medidas = sorted(round(d.get_measurement(), 2) for d in msp.query('DIMENSION'))
    assert medidas == sorted([3.0, 3.0, 0.9, 1.5, 0.6, 0.8])


def test_cada_estancia_tiene_su_nombre_y_el_que_no_cabe_va_fuera_con_llamada():
    doc, msp, _ = _dibujar()
    nombres = {e.plain_text().split('\n')[0]: e for e in msp.query('MTEXT')}
    assert set(nombres) == set(ESTANCIAS)
    # La sala, con su superficie dentro; el armario no cabe dentro (lo ocupan sus cotas): fuera, unido con una línea
    assert 'S. útil: 9,00 m²' in nombres['SALA'].plain_text()
    assert ESTANCIAS['SALA'].contains(planos._pt(nombres['SALA'].dxf.insert.vec2))
    llamadas = [e for e in msp.query('LINE') if e.dxf.layer == CONF['capas']['textos']]
    assert not ESTANCIAS['ARMARIO'].contains(planos._pt(nombres['ARMARIO'].dxf.insert.vec2))
    assert any(ESTANCIAS['ARMARIO'].contains(planos._pt(e.dxf.end.vec2)) for e in llamadas)
