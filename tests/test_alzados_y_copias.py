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


# --- Lo que señaló el revisor (1-1-2027) ----------------------------------------------------------------------------

def _con_numero(tmp_path):
    """La plantilla mínima con un atributo NUMERO en el cajetín: «EA.01» en cada lámina, «EA.03» en la de alzados."""
    from plantilla_minima import crear
    import ezdxf
    conf = crear(tmp_path / 'p.dxf')
    conf['cajetin']['campos']['numero'] = 'NUMERO'
    doc = ezdxf.readfile(conf['plantilla'])
    doc.blocks.get(conf['cajetin']['bloque']).add_attdef('NUMERO', (0.5, 0.2), dxfattribs={'height': 0.3})
    for clave, nombre in conf['laminas'].items():
        lay = doc.layouts.get(nombre)
        for ins in lay.query('INSERT'):
            if ins.dxf.name == conf['cajetin']['bloque']:
                ins.add_attrib('NUMERO', 'EA.03' if clave == 'alzado' else 'EA.01', (0.5, 0.2))
    doc.saveas(conf['plantilla'])
    return conf


def _numero(doc, nombre, conf):
    return next(a.dxf.text for i in doc.layouts.get(nombre).query('INSERT') if i.dxf.name == conf['cajetin']['bloque']
                for a in i.attribs if a.dxf.tag == 'NUMERO')


def test_laminas_escribe_el_numero_de_cada_copia_y_deja_la_sola_como_esta(tmp_path):
    import ezdxf
    import fase1
    import planos
    import roomplan
    import vistas
    import test_fase1 as base
    conf = _con_numero(tmp_path)
    r = base.escaneo()
    aj = fase1.ajustar(r, base.respuestas())
    secciones, alzados = vistas.elegir(roomplan.importar(r, ajuste=aj))
    hojas = []
    dxf = planos.laminas(None, tmp_path / 'ea.dxf', {}, secciones[:1], alzados * 6, conf=conf, hojas=hojas,
                         crear_planta=lambda d: roomplan.importar(r, d, ajuste=aj))
    doc = ezdxf.readfile(dxf)
    alzado = conf['laminas']['alzado']
    serie = [h for h in hojas if h == alzado or h.startswith(alzado + ' (')]
    assert len(serie) > 1
    assert [_numero(doc, h, conf) for h in serie] == [f'EA.03.{k}' for k in range(1, len(serie) + 1)]
    assert _numero(doc, conf['laminas']['seccion'], conf) == 'EA.01'        # una sola lámina: sin sufijo


def test_copia_con_el_nombre_en_otras_mayusculas_no_falla(tmp_path):
    import planos
    from plantilla_minima import crear
    import ezdxf
    conf = crear(tmp_path / 'p.dxf')
    doc = ezdxf.readfile(conf['plantilla'])
    nombre = conf['laminas']['alzado']
    assert doc.layouts.get(nombre.upper()) is not None  # ezdxf no distingue mayúsculas: el caso se da
    copia = planos._copiar_presentacion(doc, nombre.upper(), nombre.upper() + ' (2)')
    assert copia.name in doc.layouts.names_in_taborder()


def test_el_numero_sin_elegir_no_es_falta_y_uno_que_no_esta_si():
    import panel
    inv = {'capa': [], 'estilo_cota': [], 'estilo_texto': [], 'presentacion': [], 'bloque': ['C'],
           'atributos': {'C': ['NUM']}}
    conf = {'cajetin': {'bloque': 'C', 'campos': {}}}
    campos = {f['campo'] for f in panel.revisar(conf, inv)}
    assert 'cajetin.campos.numero' not in campos
    conf['cajetin']['campos']['numero'] = 'NUMERO'
    assert 'cajetin.campos.numero' in {f['campo'] for f in panel.revisar(conf, inv)}
    conf['cajetin']['campos']['numero'] = 'NUM'
    assert 'cajetin.campos.numero' not in {f['campo'] for f in panel.revisar(conf, inv)}
