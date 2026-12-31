"""Cuadro de superficies que la plantilla trae como tabla de AutoCAD (ACAD_TABLE): sale con las estancias reales.

La tabla de prueba imita la forma de las de los estudios (título, dos filas de cabecera con PLANTA / USO /
SUPERFICIE ÚTIL › PARCIAL, filas de estancias de ejemplo, una fila vacía y filas de totales), con nombres neutros.
"""
import io

import ezdxf
import pytest
from ezdxf.entities.acad_table import AcadTableBlockContent
from ezdxf.lldxf.extendedtags import ExtendedTags
from shapely.geometry import Polygon

from cuadro_tabla import ajustar_ventanas, formato, rellenar_tabla, tablas_superficies
from planos import rellenar_cuadro

ALTO = 0.4
ANCHOS = [2.0, 3.0, 1.5, 1.5]          # PLANTA, USO, PARCIAL, TOTAL
EJEMPLO = ['Estancia A', 'Estancia B', 'Estancia C', 'Estancia D']
INS = (50.0, -2.0)


def _tabla(doc, titulo='CUADRO DE SUPERFICIES ESTADO ACTUAL', ins=INS, cabeceras=('PLANTA', 'USO')):
    """Añade al modelo una ACAD_TABLE con su bloque anónimo, como las guarda AutoCAD. Devuelve su altura."""
    filas = 3 + len(EJEMPLO) + 1 + 2
    xs = [0.0]
    for w in ANCHOS:
        xs.append(xs[-1] + w)
    ys = [-i * ALTO for i in range(filas + 1)]
    blk = doc.blocks.new_anonymous_block('T')
    at = {'layer': 'Textos', 'color': 0, 'char_height': 0.15}

    def texto(s, col, fila, ap=5, x=None):
        cx = x if x is not None else ((xs[col] + xs[col + 1]) / 2 if ap == 5 else
                                      xs[col] + 0.05 if ap == 4 else xs[col + 1] - 0.05)
        blk.add_mtext(s, dxfattribs={**at, 'insert': (cx, ys[fila] - ALTO / 2), 'attachment_point': ap})

    def linea(x0, y0, x1, y1):
        blk.add_line((x0, y0), (x1, y1), dxfattribs={'layer': 'Textos', 'color': 0})

    texto(titulo, 0, 0, x=xs[-1] / 2)
    texto(cabeceras[0], 0, 1)
    texto(cabeceras[1], 1, 1)
    texto('SUPERFICIE ÚTIL', 2, 1, x=xs[3])
    texto('PARCIAL', 2, 2)
    texto('TOTAL', 3, 2)
    texto('ENTREPLANTA', 0, 3, ap=4)
    for i, nom in enumerate(EJEMPLO):
        texto(nom, 1, 3 + i, ap=4)
        texto('3.19 m2', 2, 3 + i, ap=6)
    texto('12.76 m2', 3, 4)                       # total de grupo, en la columna TOTAL
    texto('SUPERFICIE TOTAL USO VIVIENDA', 0, filas - 2, ap=4)
    texto('12.76 m2', 2, filas - 2, x=xs[3])
    texto('SUPERFICIE TOTAL OTROS USOS', 0, filas - 1, ap=4)
    texto('1.00 m2', 2, filas - 1, x=xs[3])
    for i, y in enumerate(ys):                    # horizontales: también entre las filas de ejemplo
        if i != filas - 2:
            linea(0, y, xs[-1], y)
    for x in xs:                                  # verticales partidas en tramos, como las de AutoCAD
        linea(x, ys[1], x, ys[3])
        linea(x, ys[3], x, ys[5])
        linea(x, ys[5], x, ys[3 + len(EJEMPLO)])
        linea(x, ys[filas - 2], x, ys[filas])
    for x in (0, xs[-1]):
        linea(x, ys[0], x, ys[1])
    tags = ['0', 'ACAD_TABLE', '5', '0', '100', 'AcDbEntity', '8', 'Textos', '62', '3', '100', 'AcDbBlockReference',
            '2', blk.name, '10', str(ins[0]), '20', str(ins[1]), '30', '0.0', '100', 'AcDbTable', '280', '0',
            '11', '1.0', '21', '0.0', '31', '0.0', '90', '22', '91', str(filas), '92', str(len(ANCHOS)),
            '93', '0', '94', '0', '95', '0', '96', '0']
    tags += [v for _ in range(filas) for v in ('141', str(ALTO))]
    tags += [v for w in ANCHOS for v in ('142', str(w))]
    t = AcadTableBlockContent.load(ExtendedTags.from_text('\n'.join(tags) + '\n'), doc)
    t.dxf.handle = None
    doc.entitydb.add(t)
    doc.modelspace().add_entity(t)
    return filas * ALTO


def _plantilla():
    doc = ezdxf.new('R2018')
    doc.layers.add('Textos', color=251)
    alto = _tabla(doc)
    lay = doc.layouts.new('Lámina')
    ancho = sum(ANCHOS)
    # la ventana del cuadro, a 1/100 (papel en cm, modelo en m), y la de la planta, mucho mayor
    cuadro = lay.add_viewport(center=(30.0, 8.0), size=(ancho + 0.2, alto + 0.2),
                              view_center_point=(INS[0] + ancho / 2, INS[1] - alto / 2), view_height=alto + 0.2)
    planta = lay.add_viewport(center=(15.0, 15.0), size=(28.0, 26.0), view_center_point=(45.0, -10.0),
                              view_height=13.0)
    return doc, cuadro, planta, alto


def _textos(doc, bloque):
    return [(e.plain_text(), round(e.dxf.insert.y, 4)) for e in doc.blocks.get(bloque).query('MTEXT')]


FILAS = [('SALÓN', 20.5), ('COCINA', 9.25)]


def test_tabla_con_las_estancias_reales_y_su_total():
    doc, *_ = _plantilla()
    r = rellenar_tabla(doc, FILAS)
    assert r is not None
    textos = [s for s, _ in _textos(doc, r['bloque'])]
    assert 'SALÓN' in textos and 'COCINA' in textos and '20,50 m²' in textos and '9,25 m²' in textos
    assert formato(29.75) in textos                                   # el total, en la fila de totales
    assert not [s for s in textos if s.endswith('m2')]                 # ningún valor de ejemplo
    assert not [s for s in textos if s in EJEMPLO or s == 'ENTREPLANTA']
    for s in ('CUADRO DE SUPERFICIES ESTADO ACTUAL', 'PARCIAL', 'SUPERFICIE TOTAL USO VIVIENDA',
              'SUPERFICIE TOTAL OTROS USOS'):
        assert s in textos                                             # título, cabeceras y rótulos, tal cual
    assert not doc.modelspace().query('ACAD_TABLE')
    ins = doc.modelspace().query('INSERT')[0]
    assert (ins.dxf.name, ins.dxf.layer, ins.dxf.color) == (r['bloque'], 'Textos', 3)   # como la tabla
    assert tuple(ins.dxf.insert)[:2] == INS


def test_filas_en_su_sitio_y_total_junto_a_su_rotulo():
    doc, *_ = _plantilla()
    r = rellenar_tabla(doc, FILAS)
    y = dict(_textos(doc, r['bloque']))
    assert y['SALÓN'] == y['20,50 m²'] == pytest.approx(-3.5 * ALTO)    # primera fila de estancias
    assert y['COCINA'] == y['9,25 m²'] == pytest.approx(-4.5 * ALTO)
    assert y[formato(29.75)] == y['SUPERFICIE TOTAL USO VIVIENDA']
    assert r['crece'] == pytest.approx((len(FILAS) - len(EJEMPLO)) * ALTO)


@pytest.mark.parametrize('n', [1, 2, 4, 7])
def test_la_tabla_crece_o_encoge_y_sus_lineas_siguen_cerradas(n):
    doc, *_ = _plantilla()
    filas = [(f'E{i}', 1.0 + i) for i in range(n)]
    r = rellenar_tabla(doc, filas)
    lineas = list(doc.blocks.get(r['bloque']).query('LINE'))
    top = -3 * ALTO
    abajo = top - n * ALTO
    horizontales = sorted({round(e.dxf.start.y, 6) for e in lineas if abs(e.dxf.start.y - e.dxf.end.y) < 1e-9})
    assert not [h for h in horizontales if abajo + 1e-6 < h < top - 1e-6]   # sin líneas entre estancias
    assert min(horizontales) == pytest.approx(abajo - 3 * ALTO)              # los totales bajan con la tabla
    for x in (0.0, 2.0, 5.0, 6.5, 8.0):                                      # cada columna, cerrada de arriba abajo
        tramos = sorted((min(e.dxf.start.y, e.dxf.end.y), max(e.dxf.start.y, e.dxf.end.y)) for e in lineas
                        if abs(e.dxf.start.x - x) < 1e-9 and abs(e.dxf.end.x - x) < 1e-9)
        y = abajo
        for y0, y1 in tramos:
            if y0 <= y + 1e-9 < y1:
                y = y1
        assert y >= top - 1e-9, x
    assert r['crece'] == pytest.approx((n - len(EJEMPLO)) * ALTO)


def test_la_ventana_del_cuadro_se_ajusta_con_el_borde_de_abajo_fijo():
    doc, cuadro, planta, alto = _plantilla()
    antes = {k: (v.dxf.center, v.dxf.height, v.dxf.view_center_point, v.dxf.view_height) for k, v in
             (('cuadro', cuadro), ('planta', planta))}
    r = rellenar_tabla(doc, [(f'E{i}', 1.0) for i in range(6)])
    assert ajustar_ventanas(doc, r['caja'], r['crece']) == 1
    c0, h0, vc0, vh0 = antes['cuadro']
    crece = 2 * ALTO
    assert cuadro.dxf.height == pytest.approx(h0 + crece)                  # 1/100: un metro, un centímetro
    assert cuadro.dxf.center[1] - cuadro.dxf.height / 2 == pytest.approx(c0[1] - h0 / 2)   # borde de abajo fijo
    assert cuadro.dxf.view_height == pytest.approx(vh0 + crece)
    assert cuadro.dxf.view_center_point[1] + cuadro.dxf.view_height / 2 == pytest.approx(vc0[1] + vh0 / 2)
    assert (planta.dxf.center, planta.dxf.height, planta.dxf.view_center_point, planta.dxf.view_height) == \
        antes['planta']                                                     # la de la planta no se toca


def test_sin_cabeceras_conocidas_no_toca_la_tabla():
    doc = ezdxf.new('R2018')
    _tabla(doc, cabeceras=('NIVEL', 'COSA'))
    assert rellenar_tabla(doc, FILAS) is None
    assert len(doc.modelspace().query('ACAD_TABLE')) == 1


def test_con_dos_tablas_elige_la_del_estado_actual():
    doc = ezdxf.new('R2018')
    _tabla(doc, titulo='CUADRO DE SUPERFICIES ESTADO REFORMADO', ins=(80.0, -2.0))
    _tabla(doc)
    assert len(tablas_superficies(doc)) == 2
    r = rellenar_tabla(doc, FILAS)
    assert r['caja'][0] == pytest.approx(INS[0])
    quedan = doc.modelspace().query('ACAD_TABLE')
    assert len(quedan) == 1 and tuple(quedan[0].dxf.insert)[:2] == (80.0, -2.0)
    doc2 = ezdxf.new('R2018')
    _tabla(doc2)
    _tabla(doc2, titulo='CUADRO DE SUPERFICIES ESTADO REFORMADO', ins=(80.0, -2.0))
    assert rellenar_tabla(doc2, FILAS, buscar='reformado')['caja'][0] == pytest.approx(80.0)


def test_rellenar_cuadro_usa_la_tabla_y_no_escribe_textos_sueltos():
    doc, *_ = _plantilla()
    conf = {'cuadro': {'capa': 'Superficies'}, 'altura_texto': 0.1, 'estilo_texto': 'Standard',
            'capas': {'textos': 'Textos'}}
    estancias = {'SALÓN': Polygon([(0, 0), (5, 0), (5, 4.1), (0, 4.1)]),
                 'COCINA': Polygon([(5.1, 0), (8.1, 0), (8.1, 3), (5.1, 3)])}
    filas = rellenar_cuadro(doc.modelspace(), conf, estancias, origen=(20, 0))
    assert dict(filas) == pytest.approx({'SALÓN': 20.5, 'COCINA': 9.0})
    assert not doc.modelspace().query('TEXT MTEXT')
    bloque = doc.modelspace().query('INSERT')[0].dxf.name
    assert formato(29.5) in [s for s, _ in _textos(doc, bloque)]


def test_el_resultado_se_guarda_y_se_vuelve_a_leer():
    doc, *_ = _plantilla()
    r = rellenar_tabla(doc, FILAS)
    s = io.StringIO()
    doc.write(s)
    d2 = ezdxf.read(io.StringIO(s.getvalue()))
    assert d2.modelspace().query('INSERT')[0].dxf.name == r['bloque']
    assert formato(29.75) in [e.plain_text() for e in d2.blocks.get(r['bloque']).query('MTEXT')]
