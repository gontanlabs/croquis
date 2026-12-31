"""Lo que salió en el ensayo de la visita (1-1-2027): alzados sin tramos de 1 cm y copias de lámina con su número."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'prototipo'))

from planos import _tramos  # noqa: E402


def test_puerta_pegada_a_la_esquina_no_deja_tramo_de_un_centimetro():
    # baño de 1,38: puerta de 0,01 a 0,63 → sin el tramo de 0,01
    assert _tramos([0.01, 0.63], 1.38) == [0.0, 0.63, 1.38]


def test_tramos_normales_se_quedan():
    assert _tramos([2.18, 2.94], 4.4) == [0.0, 2.18, 2.94, 4.4]


def test_corte_pegado_al_final_y_cortes_repetidos():
    # dintel a 2,49 en una pared de 2,50 de alto, y dos huecos que empiezan a la vez
    assert _tramos([0.9, 0.9, 2.49], 2.5) == [0.0, 0.9, 2.5]
    assert _tramos([0.0, 2.5], 2.5) == [0.0, 2.5]


def test_sin_huecos():
    assert _tramos([], 3.0) == [0.0, 3.0]


def test_las_copias_de_una_lamina_no_repiten_el_numero(tmp_path):
    import planos
    from plantilla_minima import crear
    import ezdxf
    conf = crear(tmp_path / 'p.dxf')
    conf['cajetin']['campos']['numero'] = 'NUMERO'
    doc = ezdxf.readfile(conf['plantilla'])
    blk = doc.blocks.get(conf['cajetin']['bloque'])
    blk.add_attdef('NUMERO', (0.5, 0.2), dxfattribs={'height': 0.3})
    nombre = conf['laminas']['alzado']
    lay = doc.layouts.get(nombre)
    ins = next(i for i in lay.query('INSERT') if i.dxf.name == conf['cajetin']['bloque'])
    ins.add_attrib('NUMERO', 'EA.03', (0.5, 0.2))
    copia = planos._copiar_presentacion(doc, nombre, nombre + ' (2)')
    assert planos._numerar(lay, conf, 0) == {'numero': 'EA.03.1'}
    assert planos._numerar(copia, conf, 1) == {'numero': 'EA.03.2'}
    sin = {**conf, 'cajetin': {**conf['cajetin'], 'campos': {k: v for k, v in conf['cajetin']['campos'].items()
                                                              if k != 'numero'}}}
    assert planos._numerar(copia, sin, 1) == {}           # el estudio no ha dicho cuál es: se queda como está


def test_la_copia_va_detras_de_la_original(tmp_path):
    import planos
    from plantilla_minima import crear
    import ezdxf
    conf = crear(tmp_path / 'p.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    nombre = conf['laminas']['alzado']
    planos._copiar_presentacion(doc, nombre, nombre + ' (2)')
    planos._copiar_presentacion(doc, nombre, nombre + ' (3)')
    orden = [n for n in doc.layouts.names_in_taborder() if n.lower() != 'model']
    i = orden.index(nombre)
    assert orden[i:i + 3] == [nombre, nombre + ' (2)', nombre + ' (3)']
    assert orden[-1] != nombre + ' (3)'                    # la de secciones sigue detrás
