"""En la planta, ningún texto (cotas y nombres) pisa otro ni una pared, también donde se amontonan: una franja
estrecha entre dos líneas de cota y un armario donde no cabe su nombre (casa del 21-11, pasillo y armario)."""
import math
from types import SimpleNamespace

import pytest

pytest.importorskip('shapely', reason='las láminas necesitan shapely (ver requirements-ci.txt)')
ezdxf = pytest.importorskip('ezdxf')

from shapely.geometry import box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

import planos  # noqa: E402

CONF = {'altura_texto': 0.1, 'separacion_cota': 0.35, 'estilo_cota': 'Cotas', 'estilo_texto': 'Textos',
        'capas': {'cotas': 'Cotas', 'textos': 'Textos'}}
# Caras interiores (m): una sala de 3 × 3, a su lado una franja de 0,90 y encima un armario de 0,60 × 0,80
ESTANCIAS = {'SALA': box(0, 0, 3, 3), 'FRANJA': box(3.1, 0, 4.0, 1.5), 'ARMARIO': box(3.1, 1.6, 3.7, 2.4)}


def _planta():
    exterior = box(-0.3, -0.3, 4.3, 3.3)
    macizo = exterior.difference(unary_union(list(ESTANCIAS.values())))
    return SimpleNamespace(estancias=ESTANCIAS, exterior=exterior, macizo=macizo, ventanas=[])


def _dibujar():
    doc = ezdxf.new('R2018', setup=True)
    doc.styles.add('Textos', font='arial.ttf')
    doc.dimstyles.new('Cotas', dxfattribs={'dimtxt': 0.1, 'dimasz': 0.08, 'dimexe': 0.05, 'dimexo': 0.05,
                                           'dimgap': 0.03, 'dimdec': 2, 'dimtxsty': 'Textos'})
    msp = doc.modelspace()
    omitidas = planos._cotas_y_nombres(msp, CONF, _planta(), barridos=[])
    return doc, msp, omitidas


def _cajas(doc, msp):
    """Caja de cada texto dibujado (cotas y nombres), un poco encogida para no contar los roces."""
    cajas = []
    for d in msp.query('DIMENSION'):
        for e in doc.blocks.get(d.dxf.geometry):
            if e.dxftype() == 'MTEXT':
                ang = math.radians(e.dxf.get('rotation', 0.0))
                h = e.dxf.char_height
                cajas.append((e.plain_text(), planos._caja(e.dxf.insert.vec2, (math.cos(ang), math.sin(ang)),
                                                           planos._ancho(e.plain_text(), h) * 0.95, h * 0.95)))
    for e in msp.query('MTEXT'):
        ang = math.radians(e.dxf.get('rotation', 0.0))
        h = e.dxf.char_height
        lineas = e.plain_text().split('\n')
        ancho = max(planos._ancho(t, h) for t in lineas)
        cajas.append((e.plain_text(), planos._caja(e.dxf.insert.vec2, (math.cos(ang), math.sin(ang)), ancho * 0.95,
                                                   len(lineas) * h * 1.2)))
    return cajas


def test_ningun_texto_pisa_otro_ni_una_pared():
    doc, msp, omitidas = _dibujar()
    assert omitidas == []
    cajas = _cajas(doc, msp)
    macizo = _planta().macizo
    for i, (t1, c1) in enumerate(cajas):
        assert not c1.intersects(macizo.buffer(-0.005)), f'«{t1}» pisa una pared'
        for t2, c2 in cajas[i + 1:]:
            assert not c1.intersects(c2), f'«{t1}» pisa «{t2}»'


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
    if not ESTANCIAS['ARMARIO'].contains(planos._pt(nombres['ARMARIO'].dxf.insert.vec2)):
        assert any(ESTANCIAS['ARMARIO'].contains(planos._pt(e.dxf.end.vec2)) for e in llamadas)
