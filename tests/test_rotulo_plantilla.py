"""El rótulo que la plantilla trae en el papel de cada lámina (un título bajo una raya, como «PLANTA» o
«SECCIÓN A-A'») no lo pisa el dibujo, y dice lo que hay dibujado."""
import pytest

pytest.importorskip('shapely', reason='necesita shapely (ver requirements-ci.txt)')

import ezdxf  # noqa: E402
from ezdxf import bbox  # noqa: E402

import fase1  # noqa: E402
import planos  # noqa: E402
import roomplan  # noqa: E402
import test_fase1 as base  # noqa: E402
import vistas  # noqa: E402
from plantilla_minima import crear  # noqa: E402

BAJO, SOBRE = 1.0, 0.3                  # lo que ocupa cada rótulo bajo su raya y por encima (como `_banda_libre`)


def _hoja():
    doc = ezdxf.new('R2018')
    doc.layers.add('No imprimir', plot=False)
    lay = doc.layouts.new('Lámina')
    v = lay.add_viewport(center=(21, 17.5), size=(38, 22), view_center_point=(0, 0), view_height=11)
    return doc, lay, v


def test_banda_libre_por_debajo_o_por_encima_de_la_raya():
    _, _, v = _hoja()                                        # la ventana va de 6,5 a 28,5 en el papel
    assert planos._banda_libre(v, []) == pytest.approx((6.5, 28.5))
    assert planos._banda_libre(v, [(21.0, 3, 25)]) == pytest.approx((6.5, 20.0))    # la mayor, la de abajo
    assert planos._banda_libre(v, [(9.0, 3, 25)]) == pytest.approx((9.3, 28.5))     # «PLANTA», abajo
    assert planos._banda_libre(v, [(9.0, 3, 25), (21.0, 3, 25)]) == pytest.approx((9.3, 20.0))


def test_solo_cuentan_las_rayas_que_se_imprimen_largas_y_dentro():
    doc, lay, v = _hoja()
    lay.add_line((3.5, 21.0), (25.0, 21.0))                                  # la raya del rótulo
    lay.add_line((3.5, 15.0), (25.0, 15.0), dxfattribs={'layer': 'No imprimir'})
    lay.add_line((3.5, 12.0), (8.0, 12.0))                                   # corta
    lay.add_line((3.5, 2.0), (25.0, 2.0))                                    # fuera de la ventana
    lay.add_line((3.5, 10.0), (25.0, 11.0))                                  # inclinada
    assert planos._rayas_rotulo(doc, lay, v) == [pytest.approx((21.0, 3.5, 25.0))]


def test_desplazar_lleva_el_centro_al_de_la_banda():
    _, _, v = _hoja()
    planos._desplazar_a_banda(v, (6.5, 20.0))                # centro de la banda: 13,25; de la ventana: 17,5
    assert v.dxf.view_center_point[1] == pytest.approx(4.25 * 0.5)     # 1/50: medio metro por centímetro


def _proyectar(v, e):
    """(y mín, y máx) en el papel de lo que la ventana `v` enseña de `e`; None si no se ve."""
    caja = bbox.extents([e])
    if not caja.has_data:
        return None
    k = v.dxf.view_height / v.dxf.height
    t, c = v.dxf.view_target_point, v.dxf.view_center_point
    cx, cy = t[0] + c[0], t[1] + c[1]
    ancho = v.dxf.width * k
    if caja.extmax.x < cx - ancho / 2 or caja.extmin.x > cx + ancho / 2:
        return None
    if caja.extmax.y < cy - v.dxf.view_height / 2 or caja.extmin.y > cy + v.dxf.view_height / 2:
        return None
    return (v.dxf.center[1] + (caja.extmin.y - cy) / k, v.dxf.center[1] + (caja.extmax.y - cy) / k)


def test_las_laminas_no_pisan_el_rotulo_de_la_plantilla_y_lo_rotulan(tmp_path):
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    rayas = {'distribucion': 12.0, 'seccion': 17.0}       # en el papel; la ventana va de 6,5 a 28,5
    for clave, y in rayas.items():
        lay = doc.layouts.get(conf['laminas'][clave])
        lay.add_line((3.5, y), (25.0, y))
        lay.add_mtext('EJEMPLO DE LA PLANTILLA', dxfattribs={'insert': (3.5, y - 0.05), 'attachment_point': 1,
                                                             'char_height': 0.2})
    doc.saveas(conf['plantilla'])
    r = base.escaneo()
    aj = fase1.ajustar(r, base.respuestas())
    pl = roomplan.importar(r, ajuste=aj)
    secciones, alzados = vistas.elegir(pl)
    dxf = planos.laminas(None, tmp_path / 'ea.dxf', {}, secciones[0], alzados[0], conf=conf,
                         crear_planta=lambda d: roomplan.importar(r, d, ajuste=aj))
    out = ezdxf.readfile(dxf)
    msp = out.modelspace()
    for clave, y in rayas.items():
        lay = out.layouts.get(conf['laminas'][clave])
        v = max((x for x in lay.query('VIEWPORT') if x.dxf.width < 40), key=lambda x: x.dxf.width * x.dxf.height)
        vistos = [p for p in (_proyectar(v, e) for e in msp) if p]
        assert vistos, clave
        pisan = [p for p in vistos if p[1] > y - BAJO and p[0] < y + SOBRE]
        assert not pisan, (clave, pisan[:3])
        titulos = [t.plain_text() for t in lay.query('MTEXT')]
        if clave == 'seccion':                             # dice lo que hay dibujado, no el ejemplo
            assert secciones[0]['titulo'].upper() in titulos and 'EJEMPLO DE LA PLANTILLA' not in titulos
        else:                                              # el de la planta se queda como está
            assert 'EJEMPLO DE LA PLANTILLA' in titulos
    modelo = [t.plain_text() for t in msp.query('MTEXT')]
    assert secciones[0]['titulo'] not in modelo           # con una sola vista, su título es el rótulo
    assert alzados[0]['titulo'] in modelo                 # sin rótulo en la plantilla, el suyo debajo
