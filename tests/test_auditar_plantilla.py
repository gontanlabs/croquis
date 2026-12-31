"""Auditoría de plantilla: un DXF inventado con cada problema, y uno limpio."""
import ezdxf
from ezdxf.entities.acad_table import AcadTableBlockContent
from ezdxf.lldxf.extendedtags import ExtendedTags

from auditar_plantilla import auditar, main


def _tabla(doc):
    """Una ACAD_TABLE mínima en el modelo (como en test_cuadro_tabla)."""
    blk = doc.blocks.new_anonymous_block('T')
    tags = ['0', 'ACAD_TABLE', '5', '0', '100', 'AcDbEntity', '8', '0', '100', 'AcDbBlockReference',
            '2', blk.name, '10', '0.0', '20', '0.0', '30', '0.0', '100', 'AcDbTable', '280', '0',
            '11', '1.0', '21', '0.0', '31', '0.0', '90', '22', '91', '1', '92', '1',
            '93', '0', '94', '0', '95', '0', '96', '0', '141', '0.4', '142', '2.0']
    t = AcadTableBlockContent.load(ExtendedTags.from_text('\n'.join(tags) + '\n'), doc)
    t.dxf.handle = None
    doc.entitydb.add(t)
    doc.modelspace().add_entity(t)


def _limpio(ruta, capa='Cuadro'):
    doc = ezdxf.new('R2018', setup=True)
    doc.layers.add(capa)
    doc.styles.add('Texto', font='arial.ttf')
    doc.saveas(ruta)
    return doc


def test_plantilla_limpia(tmp_path, capsys):
    p = tmp_path / 'ok.dxf'
    _limpio(p)
    assert main([str(p), '--capa-cuadro', 'Cuadro']) == 0
    assert 'Sin hallazgos' in capsys.readouterr().out


def test_cada_hallazgo(tmp_path, capsys):
    p = tmp_path / 'mala.dxf'
    doc = _limpio(p, capa='Otra')
    doc.styles.add('Viejo', font='romans.shx')
    doc.layers.get('Otra').dxf.plotstyle_handle = 'FFFF'          # estilo de impresión inexistente
    msp = doc.modelspace()
    msp.add_wipeout([(0, 0), (1, 0), (1, 1)])
    msp.add_image(doc.add_image_def('foto.png', (10, 10)), (0, 0), (1, 1))
    _tabla(doc)
    doc.saveas(p)

    doc2 = ezdxf.readfile(p)
    h = auditar(doc2, 'Cuadro')
    textos = '\n'.join(t for _, t in h)
    assert ('GRAVE', "estilo de texto «Viejo» con fuente SHX «romans.shx»") in h
    assert 'estilo de impresión que no existe' in textos and 'Otra' in textos
    assert 'WIPEOUT' in textos
    assert 'imágenes' in textos
    assert 'tablas' in textos
    assert 'falta la capa del cuadro de superficies «Cuadro»' in textos
    assert main([str(p), '--capa-cuadro', 'Cuadro']) == 1
    assert 'GRAVE' in capsys.readouterr().out


def test_tablas(tmp_path):
    doc = ezdxf.new('R2018')
    _tabla(doc)
    assert any('tablas' in t for _, t in auditar(doc))


def test_sin_fichero(tmp_path, capsys):
    assert main([str(tmp_path / 'no.dxf'), '--capa-cuadro', 'X']) == 2
