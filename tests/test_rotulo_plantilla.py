"""El rótulo que la plantilla trae en el papel de cada lámina (un título bajo una raya, como «PLANTA» o
«SECCIÓN A-A'») no lo pisa el dibujo, y dice lo que hay dibujado."""
import pytest

pytest.importorskip('shapely', reason='necesita shapely (ver requirements-ci.txt)')

import ezdxf  # noqa: E402
import numpy as np  # noqa: E402
from shapely.geometry import LineString, Point  # noqa: E402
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


def _vista_en_modelo(v):
    """(x0, y0, x1, y1) del modelo que enseña la ventana `v`."""
    k = v.dxf.view_height / v.dxf.height
    t, c = v.dxf.view_target_point, v.dxf.view_center_point
    cx, cy = t[0] + c[0], t[1] + c[1]
    w, h = v.dxf.width * k / 2, v.dxf.view_height / 2
    return cx - w, cy - h, cx + w, cy + h


@pytest.mark.parametrize('y_raya', [16.5, 27.0])      # a media altura y arriba del todo
def test_ninguna_lamina_ensena_lo_de_otra(tmp_path, y_raya):
    """Con ventanas altas y la raya del rótulo en medio o arriba, lo que enseña cada lámina no entra en lo que
    enseña otra (la de secciones no se ve en la de alzados, ni los alzados en la de la planta)."""
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    for clave, nombre in conf['laminas'].items():
        lay = doc.layouts.get(nombre)
        v = max((x for x in lay.query('VIEWPORT') if x.dxf.width < 40), key=lambda x: x.dxf.width * x.dxf.height)
        v.dxf.center, v.dxf.height, v.dxf.view_height = (21, 16.5), 26, 13        # 26 cm de alto
        if clave in ('seccion', 'alzado'):
            lay.add_line((3.5, y_raya), (25.0, y_raya))
    doc.saveas(conf['plantilla'])
    r = base.escaneo()
    aj = fase1.ajustar(r, base.respuestas())
    pl = roomplan.importar(r, ajuste=aj)
    secciones, alzados = vistas.elegir(pl)
    hojas = []
    dxf = planos.laminas(None, tmp_path / 'ea.dxf', {}, secciones, alzados, conf=conf, hojas=hojas,
                         crear_planta=lambda d: roomplan.importar(r, d, ajuste=aj))
    out = ezdxf.readfile(dxf)
    cajas = {}
    for nombre in hojas:
        lay = out.layouts.get(nombre)
        v = max((x for x in lay.query('VIEWPORT') if x.dxf.width < 40), key=lambda x: x.dxf.width * x.dxf.height)
        cajas[nombre] = _vista_en_modelo(v)
    gemelas = {conf['laminas']['distribucion'], conf['laminas']['cotas']}    # enseñan la misma planta
    nombres = list(cajas)
    for i, a in enumerate(nombres):
        for b in nombres[i + 1:]:
            if {a, b} == gemelas:
                continue
            (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = cajas[a], cajas[b]
            assert ax1 <= bx0 or bx1 <= ax0 or ay1 <= by0 or by1 <= ay0, (a, b, cajas[a], cajas[b])


def test_la_copia_de_una_lamina_no_copia_la_ventana_de_la_hoja(tmp_path):
    """Como en una plantilla guardada por AutoCAD, las ventanas de las láminas no activas van con `id` 0: la copia
    («… (2)») lleva su hoja y la ventana del dibujo, no la hoja de la original como si fuera una ventana más."""
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    for nombre in conf['laminas'].values():
        for v in doc.layouts.get(nombre).query('VIEWPORT'):
            v.dxf.id, v.dxf.status = 0, 0
    doc.saveas(conf['plantilla'])
    doc = ezdxf.readfile(conf['plantilla'])
    lay = doc.layouts.get(conf['laminas']['alzado'])
    assert [v.dxf.id for v in lay.query('VIEWPORT')] == [0, 0]          # ezdxf la guarda tal cual
    copia = planos._copiar_presentacion(doc, conf['laminas']['alzado'], 'Copia')
    vps = list(copia.query('VIEWPORT'))
    assert len(vps) == 2, [(v.dxf.id, v.dxf.width, v.dxf.height) for v in vps]


def test_el_plano_de_situacion_marca_las_vistas_de_la_lamina(tmp_path):
    """La plantilla trae en las láminas de alzados y secciones una planta pequeña de situación (otra ventana) con una
    marca de ejemplo en el papel. Se quita y se dibuja, con su estilo, una por cada vista de la lámina, con los ganchos
    hacia donde se mira."""
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    doc.layers.add('Marcas', color=1)
    for clave in ('alzado', 'seccion'):
        lay = doc.layouts.get(conf['laminas'][clave])
        lay.add_viewport(center=(5, 3), size=(6, 4), view_center_point=(0, 0), view_height=14)   # a 1/350
        lay.add_lwpolyline([(3.0, 1.2), (3.1, 1.2), (3.1, 4.8), (3.0, 4.8)],
                           dxfattribs={'layer': 'Marcas', 'color': 14, 'const_width': 0.025})
        lay.add_lwpolyline([(2.2, 1.1), (7.8, 1.1), (7.8, 4.9), (2.2, 4.9)], close=True,     # su recuadro
                           dxfattribs={'layer': 'Marcas'})
        lay.add_line((7.0, 4.0), (7.0, 4.6), dxfattribs={'layer': 'Marcas'})                # una flecha de norte
    doc.saveas(conf['plantilla'])
    r = base.escaneo()
    aj = fase1.ajustar(r, base.respuestas())
    pl = roomplan.importar(r, ajuste=aj)
    secciones, alzados = vistas.elegir(pl)
    dibujadas = []

    def crear_planta(d):
        dibujadas.append((d, roomplan.importar(r, d, ajuste=aj)))
        return dibujadas[-1][1]
    dxf = planos.laminas(None, tmp_path / 'ea.dxf', {}, secciones, alzados, conf=conf, crear_planta=crear_planta)
    d, pl_dibujada = dibujadas[-1]

    def mover(q):
        return q if isinstance(q, str) else (q[0] + d[0], q[1] + d[1])
    out = ezdxf.readfile(dxf)
    for clave, vistas_ in (('alzado', alzados), ('seccion', secciones)):
        lay = out.layouts.get(conf['laminas'][clave])
        v = next(x for x in lay.query('VIEWPORT') if x.dxf.width == pytest.approx(6))
        k = v.dxf.view_height / v.dxf.height
        vx, vy = planos._centro(v)

        def papel(q, vx=vx, vy=vy, k=k):
            return (np.array(q[:2], float) - (vx, vy)) / k + (5, 3)
        cerradas = [m for m in lay.query('LWPOLYLINE[layer=="Marcas"]') if m.closed]
        assert len(cerradas) == 1 and len(lay.query('LINE[layer=="Marcas"]')) == 1   # recuadro y norte, intactos
        marcas = [m for m in lay.query('LWPOLYLINE[layer=="Marcas"]') if not m.closed]
        assert len(marcas) == len(vistas_), (clave, len(marcas))
        for m, vista in zip(marcas, vistas_):
            assert m.dxf.color == 14 and m.dxf.const_width == pytest.approx(0.025)
            pts = [np.array(p[:2]) for p in m.get_points('xy')]
            assert len(pts) == 4 and tuple(pts[0]) != (3.0, 1.2)                    # no es la de ejemplo
            assert all(2.0 - 1e-6 <= x <= 8.0 + 1e-6 and 1.0 - 1e-6 <= y <= 5.0 + 1e-6 for x, y in pts)
            g0, g1 = pts[0] - pts[1], pts[3] - pts[2]                               # los ganchos
            assert np.linalg.norm(g0) == pytest.approx(0.1) and g0 == pytest.approx(g1)
            clave_v = 'linea' if clave == 'seccion' else 'pared'
            movida = {**vista, clave_v: [mover(q) for q in vista[clave_v]]}
            p0, p1, hacia, _ = planos._marca_de_vista(pl_dibujada, clave, movida)
            hacia = np.array(hacia[:2], float)
            assert g0 / 0.1 == pytest.approx(hacia / np.linalg.norm(hacia), abs=1e-6)   # hacia donde se mira
            linea = LineString([tuple(papel(p0)), tuple(papel(p1))])
            if clave == 'seccion':                  # sobre su línea
                assert linea.distance(Point(pts[1])) < 1e-6 and linea.distance(Point(pts[2])) < 1e-6
            else:                                   # 2 mm dentro de la estancia y 1 mm más corta por punta
                assert linea.distance(Point(pts[1])) == pytest.approx(0.2, abs=1e-6)
                assert np.linalg.norm(pts[2] - pts[1]) == pytest.approx(linea.length - 0.2, abs=1e-6)
