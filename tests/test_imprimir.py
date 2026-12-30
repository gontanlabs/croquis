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
    # Sin «plumillas» en la configuración: la que nombra la presentación, junto a la plantilla
    for n in conf['laminas'].values():
        doc.layouts.get(n).dxf_layout.dxf.current_style_sheet = 'estudio.ctb'
    cfg = tmp_path / 'estudio.json'
    cfg.write_text('{"plantilla": "%s"}' % conf['plantilla'].replace('\\', '/'), encoding='utf-8')
    monkeypatch.setattr('estudio.CONFIG', cfg)
    assert imprimir._ruta_plumillas(doc, None) == tabla
    # Con «plumillas», esa
    otra = _tabla(tmp_path / 'otra.ctb')
    cfg.write_text('{"plantilla": "%s", "plumillas": "%s"}' % (conf['plantilla'].replace('\\', '/'),
                                                               str(otra).replace('\\', '/')), encoding='utf-8')
    assert imprimir._ruta_plumillas(doc, None) == otra


def test_avisa_de_las_fuentes_shx_que_no_estan(lamina, tmp_path, capsys):
    dxf, conf = lamina
    doc = ezdxf.readfile(dxf)
    doc.styles.add('Rotulos', font='no-existe-croquis.shx')
    doc.saveas(dxf)
    imprimir.imprimir(dxf, [conf['laminas']['seccion']], motor='ezdxf', plumillas=_tabla(tmp_path / 't.ctb'))
    assert 'no-existe-croquis.shx' in capsys.readouterr().err


def test_comparar_pdf_mide_el_solape_con_holgura():
    import numpy as np
    from comparar_pdf import solape
    a = np.zeros((50, 50), bool)
    a[10:40, 20] = True                       # una raya vertical
    assert solape(a, a) == (1.0, 1.0)
    assert solape(a, np.roll(a, 2, axis=1)) == (1.0, 1.0)      # 2 px: dentro de la holgura
    assert solape(a, np.roll(a, 3, axis=1)) == (0.0, 0.0)      # 3 px: fuera
