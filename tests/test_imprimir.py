"""PDF sin AutoCAD (`docs/specs/pdf-sin-autocad.md`): las láminas de la plantilla mínima, impresas con ezdxf, salen en
su papel, en su sitio y con las plumillas de una tabla inventada; y el `.ctb` con tildes en cp1252 se lee."""
import struct
import zlib

import pytest

ezdxf = pytest.importorskip('ezdxf')
pymupdf = pytest.importorskip('pymupdf')

from ezdxf.addons import acadctb  # noqa: E402

import imprimir  # noqa: E402
from plantilla_minima import crear  # noqa: E402

MM = 25.4 / 72          # milímetros por punto de PDF


def _tabla(ruta, descripcion='Plumillas de prueba'):
    """Una tabla inventada: ACI 7 a 0,50 mm en rojo puro; ACI 1 a 0,13 mm, de su color."""
    t = acadctb.new_ctb()
    t.description = descripcion
    t[7].color = (255, 0, 0)
    t[7].set_lineweight(0.5)
    t[1].set_lineweight(0.13)
    t.save(str(ruta))
    return ruta


def _en_cp1252(ruta):
    """El mismo `.ctb`, con el texto en cp1252 en vez de UTF-8 (como los que guarda AutoCAD en Windows)."""
    crudo = ruta.read_bytes()
    texto = imprimir.cuerpo_ctb(crudo).decode('utf-8') + chr(0)
    cuerpo = texto.encode('cp1252')
    comp = zlib.compress(cuerpo)
    ruta.write_bytes(crudo[:48] + struct.pack('<LLL', zlib.adler32(comp), len(cuerpo), len(comp)) + comp)
    return ruta


def _trazos(pdf):
    with pymupdf.open(pdf) as doc:
        assert len(doc) == 1
        pagina = doc[0]
        return pagina.rect, pagina.get_drawings()


@pytest.fixture
def lamina(tmp_path):
    """La plantilla mínima con una línea en la lámina de distribución, sobre el papel, de (5, 2) a (15, 2) cm."""
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    nombre = conf['laminas']['distribucion']
    doc.layouts.get(nombre).add_line((5, 2), (15, 2), dxfattribs={'color': 7})
    dxf = tmp_path / 'hoja.dxf'
    doc.saveas(dxf)
    return dxf, conf


def test_una_hoja_a3_por_lamina_con_el_dibujo_en_su_sitio(lamina, tmp_path):
    dxf, conf = lamina
    nombres = list(conf['laminas'].values())
    pdfs = imprimir.imprimir(dxf, nombres, carpeta=tmp_path / 'pdf', motor='ezdxf', plumillas=_tabla(tmp_path / 't.ctb'))
    assert [p.name for p in pdfs] == [imprimir._nombre_pdf(dxf, tmp_path, n).name for n in nombres]
    for p in pdfs:
        rect, _ = _trazos(p)
        assert rect.width * MM == pytest.approx(420, abs=1) and rect.height * MM == pytest.approx(297, abs=1), p
    # La presentación va en cm (escala 10:1) sin márgenes: (5, 2) cm cae a 50 mm del borde izquierdo y 20 mm del de abajo
    rect, trazos = _trazos(pdfs[0])
    linea = [d for d in trazos if d['rect'].height < 3 and abs(d['rect'].width * MM - 100) < 1]
    assert linea, 'la línea de 10 cm no está'
    r = linea[0]['rect']
    assert r.x0 * MM == pytest.approx(50, abs=0.5)
    assert (rect.height - r.y0) * MM == pytest.approx(20, abs=0.5)


def test_la_linea_de_aci_7_sale_con_el_grosor_y_el_color_de_la_tabla(lamina, tmp_path):
    dxf, conf = lamina
    pdf, = imprimir.imprimir(dxf, [conf['laminas']['distribucion']], motor='ezdxf',
                             plumillas=_tabla(tmp_path / 't.ctb'))
    _, trazos = _trazos(pdf)
    linea = [d for d in trazos if d['rect'].height < 3 and abs(d['rect'].width * MM - 100) < 1][0]
    assert linea['width'] * MM == pytest.approx(0.5, abs=0.01)
    assert linea['color'] == pytest.approx((1.0, 0.0, 0.0))


def test_el_grosor_de_la_tabla_vale_tambien_por_capa(tmp_path):
    """Todo lo de Croquis va «PorCapa»: el grosor sale del color de la capa (ezdxf solo miraba el del objeto)."""
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    doc.layers.add('Fina', color=1)
    nombre = conf['laminas']['cotas']
    doc.layouts.get(nombre).add_line((5, 2), (15, 2), dxfattribs={'layer': 'Fina'})
    dxf = tmp_path / 'hoja.dxf'
    doc.saveas(dxf)
    pdf, = imprimir.imprimir(dxf, [nombre], motor='ezdxf', plumillas=_tabla(tmp_path / 't.ctb'))
    _, trazos = _trazos(pdf)
    linea = [d for d in trazos if d['rect'].height < 3 and abs(d['rect'].width * MM - 100) < 1][0]
    assert linea['width'] * MM == pytest.approx(0.13, abs=0.01)


def test_el_marco_de_la_ventana_se_imprime_como_en_autocad(lamina, tmp_path):
    dxf, conf = lamina
    pdf, = imprimir.imprimir(dxf, [conf['laminas']['distribucion']], motor='ezdxf',
                             plumillas=_tabla(tmp_path / 't.ctb'))
    _, trazos = _trazos(pdf)
    # La ventana de la plantilla mínima: 38 × 22 cm
    assert any(abs(d['rect'].width * MM - 380) < 1 and abs(d['rect'].height * MM - 220) < 1 for d in trazos)


def test_el_ctb_en_cp1252_se_lee(tmp_path):
    ruta = _en_cp1252(_tabla(tmp_path / 't.ctb', descripcion='Plumillas del estudio, versión de 2020'))
    with pytest.raises(UnicodeDecodeError):      # lo que le pasa a ezdxf solo
        acadctb.load(str(ruta))
    t = imprimir.leer_ctb(ruta)
    assert t.description == 'Plumillas del estudio, versión de 2020'
    assert t.get_lineweight(7) == pytest.approx(0.5)
    assert t[7].color == (255, 0, 0)


def test_sin_autocad_imprime_ezdxf(lamina, tmp_path, monkeypatch):
    dxf, conf = lamina
    monkeypatch.setattr(imprimir, 'ACCORE', tmp_path / 'no-hay-autocad' / 'accoreconsole.exe')
    monkeypatch.setattr('estudio.CONFIG', tmp_path / 'sin-config.json')
    monkeypatch.delenv('CROQUIS_MOTOR', raising=False)
    pdfs = imprimir.imprimir(dxf, [conf['laminas']['seccion']])
    assert len(pdfs) == 1 and pdfs[0].stat().st_size > 0


def test_las_plumillas_salen_de_la_configuracion_o_de_la_presentacion(tmp_path, monkeypatch):
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    tabla = _tabla(tmp_path / 'estudio.ctb')
    # Sin «plumillas» en la configuración: la que nombra cada presentación, junto a la plantilla
    dist, cotas = (doc.layouts.get(conf['laminas'][k]) for k in ('distribucion', 'cotas'))
    dist.dxf_layout.dxf.current_style_sheet = 'estudio.ctb'
    cotas.dxf_layout.dxf.current_style_sheet = 'cotas.ctb'
    de_cotas = _tabla(tmp_path / 'cotas.ctb')
    cfg = tmp_path / 'estudio.json'
    cfg.write_text('{"plantilla": "%s"}' % conf['plantilla'].replace('\\', '/'), encoding='utf-8')
    monkeypatch.setattr('estudio.CONFIG', cfg)
    assert imprimir._ruta_plumillas(dist, None) == tabla
    assert imprimir._ruta_plumillas(cotas, None) == de_cotas
    # Con «plumillas», esa para todas
    otra = _tabla(tmp_path / 'otra.ctb')
    cfg.write_text('{"plantilla": "%s", "plumillas": "%s"}' % (conf['plantilla'].replace('\\', '/'),
                                                               str(otra).replace('\\', '/')), encoding='utf-8')
    assert imprimir._ruta_plumillas(dist, None) == otra
    assert imprimir._ruta_plumillas(cotas, None) == otra


def test_fase1_saca_los_pdf_sin_autocad(tmp_path, monkeypatch):
    pytest.importorskip('shapely')
    import json

    import fase1
    from test_fase1 import escaneo, respuestas
    monkeypatch.setenv('ACCORECONSOLE', str(tmp_path / 'no-hay-autocad.exe'))
    monkeypatch.setattr(imprimir, 'ACCORE', imprimir._accore())
    monkeypatch.setattr('estudio.CONFIG', tmp_path / 'sin-config.json')
    monkeypatch.delenv('CROQUIS_MOTOR', raising=False)
    room, resp = tmp_path / 'room.json', tmp_path / 'respuestas.json'
    room.write_text(json.dumps(escaneo()), encoding='utf-8')
    resp.write_text(json.dumps(respuestas()), encoding='utf-8')
    assert fase1.main([str(room), str(resp), str(tmp_path / 'piso.dxf'), '--plantilla-minima', '--pdf']) == 0
    assert len(list(tmp_path.glob('piso-*.pdf'))) >= 4


def test_avisa_de_las_fuentes_shx_que_no_estan(lamina, tmp_path, capsys):
    dxf, conf = lamina
    doc = ezdxf.readfile(dxf)
    doc.styles.add('Rotulos', font='no-existe-croquis.shx')
    doc.styles.add('Sin extension', font='no-existe-croquis-2')     # sin «.shx»: también es SHX
    doc.saveas(dxf)
    imprimir.imprimir(dxf, [conf['laminas']['seccion']], motor='ezdxf', plumillas=_tabla(tmp_path / 't.ctb'))
    err = capsys.readouterr().err
    assert 'no-existe-croquis.shx' in err and 'no-existe-croquis-2' in err


def test_avisa_de_lo_que_no_se_aplica(lamina, tmp_path, capsys):
    dxf, conf = lamina
    doc = ezdxf.readfile(dxf)
    d = doc.layouts.get(conf['laminas']['seccion']).dxf_layout.dxf
    d.plot_type = 1                                                  # «Extensión»
    doc.saveas(dxf)
    imprimir.imprimir(dxf, [conf['laminas']['seccion']], motor='ezdxf', plumillas=_tabla(tmp_path / 't.ctb'))
    err = capsys.readouterr().err
    assert 'Presentación' in err and 'tipo 1' in err


def test_comparar_pdf_mide_el_solape_con_holgura():
    import numpy as np
    from comparar_pdf import solape
    a = np.zeros((50, 50), bool)
    a[10:40, 20] = True                       # una raya vertical
    assert solape(a, a) == (1.0, 1.0)
    assert solape(a, np.roll(a, 2, axis=1)) == (1.0, 1.0)      # 2 px: dentro de la holgura
    assert solape(a, np.roll(a, 3, axis=1)) == (0.0, 0.0)      # 3 px: fuera


def _linea_de_10_cm(trazos):
    return [t for t in trazos if t['rect'].height < 3 and abs(t['rect'].width * MM - 100) < 1][0]


def test_margenes_y_desfase_de_origen(tmp_path):
    """Con márgenes y desfase de origen, el (0, 0) del papel va a la esquina del área imprimible más el desfase."""
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    nombre = conf['laminas']['distribucion']
    lay = doc.layouts.get(nombre)
    d = lay.dxf_layout.dxf
    d.left_margin, d.bottom_margin, d.right_margin, d.top_margin = 6.0, 8.0, 4.0, 3.0
    d.plot_origin_x_offset, d.plot_origin_y_offset = 10.0, 5.0
    lay.add_line((5, 2), (15, 2), dxfattribs={'color': 7})
    dxf = tmp_path / 'hoja.dxf'
    doc.saveas(dxf)
    pdf, = imprimir.imprimir(dxf, [nombre], motor='ezdxf', plumillas=_tabla(tmp_path / 't.ctb'))
    rect, trazos = _trazos(pdf)
    r = _linea_de_10_cm(trazos)['rect']
    assert r.x0 * MM == pytest.approx(6 + 10 + 50, abs=0.5)
    assert (rect.height - r.y0) * MM == pytest.approx(8 + 5 + 20, abs=0.5)


def test_el_grosor_de_la_tabla_vale_tambien_por_bloque(tmp_path):
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    doc.blocks.new('Raya').add_line((0, 0), (10, 0), dxfattribs={'color': 0})      # PorBloque
    nombre = conf['laminas']['cotas']
    doc.layouts.get(nombre).add_blockref('Raya', (5, 2), dxfattribs={'color': 1})
    dxf = tmp_path / 'hoja.dxf'
    doc.saveas(dxf)
    pdf, = imprimir.imprimir(dxf, [nombre], motor='ezdxf', plumillas=_tabla(tmp_path / 't.ctb'))
    assert _linea_de_10_cm(_trazos(pdf)[1])['width'] * MM == pytest.approx(0.13, abs=0.01)


def test_con_grosor_del_objeto_en_la_tabla_sale_el_del_objeto(tmp_path):
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    nombre = conf['laminas']['cotas']
    doc.layouts.get(nombre).add_line((5, 2), (15, 2), dxfattribs={'color': 3, 'lineweight': 35})
    dxf = tmp_path / 'hoja.dxf'
    doc.saveas(dxf)
    acadctb.new_ctb().save(str(tmp_path / 'objeto.ctb'))     # nueva: todos los colores, con el grosor del objeto
    pdf, = imprimir.imprimir(dxf, [nombre], motor='ezdxf', plumillas=tmp_path / 'objeto.ctb')
    assert _linea_de_10_cm(_trazos(pdf)[1])['width'] * MM == pytest.approx(0.35, abs=0.01)


def test_comparar_pdf_no_compara_papeles_distintos():
    import numpy as np
    from comparar_pdf import solape
    with pytest.raises(ValueError):
        solape(np.zeros((1169, 1654), bool), np.zeros((827, 1169), bool))


def _hoja_con_planta(tmp_path, apagar=None):
    """La plantilla mínima con una raya de 2 m en el modelo, en el centro de lo que ve la ventana de la lámina: a 1/50
    sale de 40 mm, centrada en (210, 175) mm del papel. Las ventanas, como las guarda AutoCAD en una presentación que
    no está activa: `id` y `status` 0 (plantilla real del estudio, 31-12)."""
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    doc.modelspace().add_line((-1, 0), (1, 0), dxfattribs={'color': 7})
    nombre = conf['laminas']['distribucion']
    for vp in doc.layouts.get(nombre).query('VIEWPORT'):
        vp.dxf.id, vp.dxf.status = 0, 0
        if apagar and vp.dxf.width < 40:
            vp.dxf.flags |= ezdxf.lldxf.const.VSF_TURN_VIEWPORT_OFF
    dxf = tmp_path / 'hoja.dxf'
    doc.saveas(dxf)
    return dxf, nombre


def _rayas(trazos, largo):
    return [t['rect'] for t in trazos if t['rect'].height < 3 and abs(t['rect'].width * MM - largo) < 1]


def test_las_ventanas_de_una_lamina_no_activa_se_imprimen(tmp_path):
    """Sin esto, ezdxf no dibujaba la planta (las daba por apagadas) y pintaba el marco de la propia hoja."""
    dxf, nombre = _hoja_con_planta(tmp_path)
    pdf, = imprimir.imprimir(dxf, [nombre], motor='ezdxf', plumillas=_tabla(tmp_path / 't.ctb'))
    rect, trazos = _trazos(pdf)
    raya, = _rayas(trazos, 40)
    assert raya.x0 * MM == pytest.approx(190, abs=0.5) and (rect.height - raya.y0) * MM == pytest.approx(175, abs=0.5)
    # el marco de la ventana (38 × 22 cm) sí; el de la hoja (46,2 cm de ancho), no
    assert any(abs(t['rect'].width * MM - 380) < 1 and abs(t['rect'].height * MM - 220) < 1 for t in trazos)
    assert not any(t['rect'].width * MM > 420 for t in trazos)


def test_una_ventana_apagada_a_proposito_no_sale(tmp_path):
    dxf, nombre = _hoja_con_planta(tmp_path, apagar=True)
    pdf, = imprimir.imprimir(dxf, [nombre], motor='ezdxf', plumillas=_tabla(tmp_path / 't.ctb'))
    _, trazos = _trazos(pdf)
    assert not _rayas(trazos, 40)


@pytest.mark.parametrize('centrar, x, y', [(True, 100 + 20, 48.5 + 10), (False, 10 + 20, 5 + 10)])
def test_area_ventana_centrada_o_desde_su_esquina(tmp_path, centrar, x, y):
    """«Ventana» de (3, 1) a (25, 21) cm: centrada, sobra papel por los lados (420 - 220) / 2 = 100 mm y
    (297 - 200) / 2 = 48,5 mm; sin centrar, su esquina va al origen más el desfase (10, 5) mm. La raya, en (5, 2) cm:
    2 cm a la derecha y 1 cm por encima de la esquina de la ventana."""
    conf = crear(tmp_path / 'plantilla.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    nombre = conf['laminas']['distribucion']
    lay = doc.layouts.get(nombre)
    d = lay.dxf_layout.dxf
    d.plot_type = 4
    d.plot_window_x1, d.plot_window_y1, d.plot_window_x2, d.plot_window_y2 = 25, 21, 3, 1   # al revés, a propósito
    d.plot_origin_x_offset, d.plot_origin_y_offset = 10.0, 5.0
    d.plot_layout_flags = (d.plot_layout_flags | 4) if centrar else (d.plot_layout_flags & ~4)
    lay.add_line((5, 2), (15, 2), dxfattribs={'color': 7})
    dxf = tmp_path / 'hoja.dxf'
    doc.saveas(dxf)
    pdf, = imprimir.imprimir(dxf, [nombre], motor='ezdxf', plumillas=_tabla(tmp_path / 't.ctb'))
    rect, trazos = _trazos(pdf)
    r = _linea_de_10_cm(trazos)['rect']
    assert r.x0 * MM == pytest.approx(x, abs=0.5) and (rect.height - r.y0) * MM == pytest.approx(y, abs=0.5)
