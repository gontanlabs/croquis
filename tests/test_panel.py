"""Panel web del estudio (spec `docs/specs/panel-web.md`): plantilla y plumillas, revisión de los nombres de
`estudio.json` contra la plantilla, viviendas, planos y descargas. Con la plantilla mínima y el piso inventado de
`test_fase1` (sin datos de nadie)."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

pytest.importorskip('shapely', reason='el panel necesita shapely (ver requirements-ci.txt)')
ezdxf = pytest.importorskip('ezdxf')
from ezdxf.addons import acadctb  # noqa: E402

import estudio  # noqa: E402
import panel  # noqa: E402
from plantilla_minima import crear  # noqa: E402
from test_fase1 import escaneo, respuestas  # noqa: E402


@pytest.fixture
def config(tmp_path, monkeypatch):
    """Carpeta del estudio vacía, en una carpeta temporal (no la de `~/.croquis`)."""
    ruta = tmp_path / 'estudio' / 'estudio.json'
    monkeypatch.setattr(estudio, 'CONFIG', ruta)
    return ruta


def _plantilla(tmp_path, nombre='subida.dxf', renombrar=None):
    """La plantilla mínima, con una lámina de nombre con tilde; `renombrar`: (capa, nombre nuevo)."""
    ruta = tmp_path / nombre
    conf = crear(ruta)
    doc = ezdxf.readfile(ruta)
    doc.layouts.rename(conf['laminas']['distribucion'], 'Estado actual - Distribución')
    if renombrar:
        doc.layers.get(renombrar[0]).rename(renombrar[1])
    doc.saveas(ruta)
    return ruta


def _ctb(tmp_path, nombre='subida.ctb'):
    ruta = tmp_path / nombre
    acadctb.new_ctb().save(str(ruta))
    return ruta


def _escaneo(datos, ident='piso/ipad/20261230-101500', resp=None):
    c = datos / ident
    c.mkdir(parents=True)
    (c / 'room.json').write_text(json.dumps(escaneo()), encoding='utf-8')
    (c / 'estado.json').write_text(json.dumps({'nombre': 'Piso inventado', 'id': ident,
                                               'respuestas': respuestas() if resp is None else resp}),
                                   encoding='utf-8')
    return ident


def test_sin_estudio_parte_del_ejemplo(config):
    e = panel.estado(config)
    assert not e['configurado'] and e['plantilla'] is None and not e['listo']
    assert {c['campo']: c['valor'] for c in e['campos']}['capas.muro'] == 'Muros'


def test_subir_plantilla_y_plumillas_y_corregir_la_lamina(tmp_path, config):
    e = panel.subir_plantilla(_plantilla(tmp_path), config)
    assert e['plantilla'] == 'plantilla.dxf' and (config.parent / 'plantilla.dxf').is_file()
    assert not (tmp_path / 'subida.dxf').exists()                 # la subida temporal se quita
    # Solo falta la lámina renombrada, y el desplegable ofrece el nombre con tilde
    assert [f['campo'] for f in e['faltas']] == ['laminas.distribucion']
    assert 'no está en la plantilla' in e['faltas'][0]['texto']
    campo = next(c for c in e['campos'] if c['campo'] == 'laminas.distribucion')
    assert 'Estado actual - Distribución' in campo['opciones']
    e = panel.guardar({'laminas.distribucion': 'Estado actual - Distribución', 'separacion_cota': '0,4'}, config)
    assert e['faltas'] == [] and e['listo'] is True                 # sin plumillas también: se imprime sin ellas
    conf = json.loads(config.read_text(encoding='utf-8'))
    assert conf['separacion_cota'] == 0.4 and conf['plantilla'] == str(config.parent / 'plantilla.dxf')
    e = panel.subir_plumillas(_ctb(tmp_path), config)
    assert e['plumillas'] == 'plumillas.ctb'
    assert estudio.leer_config(config)['plumillas'] == str(config.parent / 'plumillas.ctb')


def test_listo_cuando_los_nombres_cuadran(tmp_path, config):
    ruta = tmp_path / 'tal-cual.dxf'
    crear(ruta)
    assert panel.subir_plantilla(ruta, config)['listo'] is True


def test_capa_renombrada_sale_con_su_nombre(tmp_path, config):
    e = panel.subir_plantilla(_plantilla(tmp_path, renombrar=('Muros', 'MUROS EXISTENTES')), config)
    textos = [f['texto'] for f in e['faltas']]
    assert 'La capa «Muros» no está en la plantilla' in textos


def test_atributo_del_cajetin_que_no_esta(tmp_path, config):
    panel.subir_plantilla(_plantilla(tmp_path), config)
    e = panel.guardar({'cajetin.campos.fecha': 'FECHA_OBRA'}, config)
    assert 'El atributo «FECHA_OBRA» no está en el bloque «Cajetin_A3»' in [f['texto'] for f in e['faltas']]


@pytest.mark.parametrize('contenido, palabra', [(b'AC1032\x00\x00basura', 'DWG'), (b'esto no es un dxf', 'DXF')])
def test_plantilla_rota_no_pisa_la_anterior(tmp_path, config, contenido, palabra):
    panel.subir_plantilla(_plantilla(tmp_path), config)
    antes = (config.parent / 'plantilla.dxf').read_bytes(), config.read_text(encoding='utf-8')
    rota = tmp_path / 'rota.dxf'
    rota.write_bytes(contenido)
    with pytest.raises(panel.ErrorPanel, match=palabra):
        panel.subir_plantilla(rota, config)
    assert ((config.parent / 'plantilla.dxf').read_bytes(), config.read_text(encoding='utf-8')) == antes


def test_plumillas_rotas_no_pisan_las_anteriores(tmp_path, config):
    panel.subir_plumillas(_ctb(tmp_path), config)
    antes = (config.parent / 'plumillas.ctb').read_bytes(), config.read_text(encoding='utf-8')
    rota = tmp_path / 'rota.ctb'
    rota.write_bytes(b'PIAFILEVERSION_2.0,CTBVER1,compress\r\npmzlibcodec' + b'\0' * 40)
    with pytest.raises(panel.ErrorPanel, match='plumillas'):
        panel.subir_plumillas(rota, config)
    assert ((config.parent / 'plumillas.ctb').read_bytes(), config.read_text(encoding='utf-8')) == antes


def test_plantilla_en_uso_se_puede_sustituir(tmp_path, config):
    """La plantilla se lee a memoria: mientras ezdxf la analiza no está abierta y una subida nueva puede sustituirla
    (en Windows, `os.replace` sobre un fichero abierto falla)."""
    import os
    panel.subir_plantilla(_plantilla(tmp_path), config)
    plantilla = config.parent / 'plantilla.dxf'
    nueva = _plantilla(tmp_path, 'nueva.dxf', renombrar=('Cotas', 'COTAS_NUEVAS'))
    original = estudio.ezdxf.read

    def leer_y_sustituir(*a, **k):                    # a mitad del análisis llega la plantilla nueva
        os.replace(nueva, plantilla)
        return original(*a, **k)
    estudio.ezdxf.read = leer_y_sustituir
    try:
        doc = estudio.abrir_dxf(plantilla)
    finally:
        estudio.ezdxf.read = original
    assert 'Cotas' in doc.layers and 'COTAS_NUEVAS' in estudio.abrir_dxf(plantilla).layers


def test_un_escaneo_roto_no_tumba_la_lista(tmp_path):
    datos = tmp_path / 'datos'
    bueno = _escaneo(datos)
    roto = 'otro/ipad/20261231-090000'
    (datos / roto).mkdir(parents=True)
    (datos / roto / 'estado.json').write_text('{"nombre": "a medio escrib', encoding='utf-8')
    lista = {v['id']: v for v in panel.viviendas(datos)}
    assert lista[bueno]['nombre'] == 'Piso inventado' and 'error' not in lista[bueno]
    assert lista[roto]['nombre'] == roto and lista[roto]['error']


def test_a_la_vez_no_falla(tmp_path, config):
    """Dos pestañas: subidas, guardados y lecturas a la vez (en Windows, sustituir un fichero abierto fallaba)."""
    from concurrent.futures import ThreadPoolExecutor
    panel.subir_plantilla(_plantilla(tmp_path), config)
    ctbs = [_ctb(tmp_path, f'c{i}.ctb') for i in range(8)]
    trabajos = ([lambda f=f: panel.subir_plumillas(f, config) for f in ctbs]
                + [lambda i=i: panel.guardar({'altura_texto': 0.1 + i / 100}, config) for i in range(8)]
                + [lambda: panel.estado(config) for _ in range(16)])
    with ThreadPoolExecutor(8) as ex:
        for r in [ex.submit(t) for t in trabajos]:
            r.result()
    conf = json.loads(config.read_text(encoding='utf-8'))
    assert conf['plumillas'].endswith('plumillas.ctb') and 0.1 <= conf['altura_texto'] < 0.18


def test_guardar_rechaza_lo_que_no_es_del_estudio(config):
    with pytest.raises(panel.ErrorPanel):
        panel.guardar({'plantilla': 'C:/otra.dxf'}, config)
    with pytest.raises(panel.ErrorPanel, match='no es un número'):
        panel.guardar({'altura_texto': 'alta'}, config)


def test_sacar_planos_sin_estudio_dice_que_falta(tmp_path, config):
    datos = tmp_path / 'datos'
    ident = _escaneo(datos)
    with pytest.raises(panel.ErrorPanel, match='Falta la plantilla'):
        panel.sacar_planos(datos, ident, config)


def test_viviendas_planos_y_descargas(tmp_path, config):
    ruta = tmp_path / 'tal-cual.dxf'
    crear(ruta)
    panel.subir_plantilla(ruta, config)
    panel.subir_plumillas(_ctb(tmp_path), config)
    datos = tmp_path / 'datos'
    ident = _escaneo(datos)
    otro = _escaneo(datos, 'piso/ipad/20261229-090000', resp={})     # otro, sin medir, tocado después
    lista = panel.viviendas(datos)
    assert [v['id'] for v in lista] == [otro, ident]                  # primero, el último que se ha tocado
    fila = next(v for v in lista if v['id'] == ident)
    assert fila['nombre'] == 'Piso inventado' and fila['fecha'] == '30/12/2026 10:15'
    assert 0 < fila['hechas'] <= fila['total'] and fila['dxf'] is None and fila['pdfs'] == []
    sin_medir = next(v for v in lista if v['id'] != ident)
    assert sin_medir['hechas'] == 0

    caj = {'promotor': 'Promotora Ñandú', 'referencia': 'EXP-0042', 'direccion': 'Calle Inventada 1, 3.º B'}
    panel.guardar_cajetin(datos, ident, caj)              # guardado antes: sale aunque no llegue con los planos
    r = panel.sacar_planos(datos, ident, config)
    v = r['vivienda']
    assert v['dxf'] == f'/planos/{ident}/estado-actual.dxf' and len(v['pdfs']) >= 4
    assert v['cajetin'] == caj                                         # lo del cajetín, guardado y en los planos
    doc = ezdxf.readfile(datos / ident / 'estado-actual.dxf')
    textos = {a.dxf.text for lay in doc.layouts for i in lay.query('INSERT') for a in i.attribs}
    assert set(caj.values()) <= textos, textos
    assert next(x for x in panel.viviendas(datos) if x['id'] == ident)['fecha_planos']
    nombre, cuerpo = panel.zip_vivienda(datos, ident)
    assert nombre == 'piso-inventado-20261230-101500.zip' and cuerpo[:2] == b'PK'


@pytest.fixture
def servidor(tmp_path, config, monkeypatch):
    import servidor as srv
    datos = tmp_path / 'datos'
    datos.mkdir()
    monkeypatch.setattr(srv, 'DATOS', datos)
    s = ThreadingHTTPServer(('127.0.0.1', 0), srv.Manejador)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{s.server_address[1]}', datos
    s.shutdown()


def _pedir(url, cuerpo=None, json_=None):
    datos = json.dumps(json_).encode() if json_ is not None else cuerpo
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=datos, method='POST' if datos is not None else 'GET')) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def test_api_del_panel(tmp_path, servidor):
    base, datos = servidor
    ruta = tmp_path / 'tal-cual.dxf'
    crear(ruta)
    codigo, _, cuerpo = _pedir(base + '/api/estudio/plantilla', ruta.read_bytes())
    assert codigo == 200 and json.loads(cuerpo)['listo'] is True
    codigo, _, cuerpo = _pedir(base + '/api/estudio/plumillas', b'nada')
    assert codigo == 400 and 'plumillas' in json.loads(cuerpo)['error']
    codigo, _, cuerpo = _pedir(base + '/api/estudio', json_={'altura_texto': 'x'})
    assert codigo == 400

    ident = _escaneo(datos)
    codigo, _, cuerpo = _pedir(base + '/api/viviendas')
    assert codigo == 200 and json.loads(cuerpo)[0]['id'] == ident
    codigo, _, cuerpo = _pedir(base + '/api/sacar-planos', json_={'id': ident})
    assert codigo == 200, cuerpo
    v = json.loads(cuerpo)['vivienda']
    codigo, cab, cuerpo = _pedir(base + v['dxf'])
    assert codigo == 200 and 'attachment' in cab['Content-Disposition'] and b'SECTION' in cuerpo[:200]
    codigo, cab, cuerpo = _pedir(base + v['pdfs'][0]['url'])
    assert codigo == 200 and cuerpo[:4] == b'%PDF'
    codigo, cab, cuerpo = _pedir(base + '/api/zip?id=' + ident)
    assert codigo == 200 and cuerpo[:2] == b'PK' and '.zip' in cab['Content-Disposition']


@pytest.mark.parametrize('ruta', ['/planos/../estudio/plantilla.dxf', '/planos/..%2Festudio%2Fplantilla.dxf',
                                  '/planos/piso/..%2F..%2Festudio%2Fplantilla.dxf',
                                  '/planos/..%5Cestudio%5Cplantilla.dxf', '/api/vivienda?id=../estudio',
                                  '/api/zip?id=..'])
def test_api_no_sale_de_levantamientos(tmp_path, servidor, ruta):
    base, datos = servidor
    crear(tmp_path / 'estudio' / 'plantilla.dxf')               # algo que robar fuera de levantamientos
    codigo, _, _ = _pedir(base + ruta)
    assert codigo == 404


def test_api_plantilla_grande_y_tope(tmp_path, servidor, monkeypatch):
    """Una plantilla mínima inflada sube a trozos; dos subidas a la vez no comparten el temporal; lo que pasa del
    tope da 413 y no deja nada."""
    from concurrent.futures import ThreadPoolExecutor
    import servidor as srv
    base, _ = servidor
    monkeypatch.setattr(srv, 'TROZO', 128 << 10)       # en Linux (LF) pesa menos
    ruta = tmp_path / 'inflada.dxf'
    crear(ruta)
    doc = ezdxf.readfile(ruta)
    msp = doc.modelspace()
    for i in range(8000):
        msp.add_line((i, 0), (i, 1))
    doc.saveas(ruta)
    cuerpo = ruta.read_bytes()
    assert len(cuerpo) > 4 * srv.TROZO                # varios trozos de la subida
    with ThreadPoolExecutor(2) as ex:
        res = list(ex.map(lambda _: _pedir(base + '/api/estudio/plantilla', cuerpo), range(2)))
    assert [c for c, _, _ in res] == [200, 200], [b[:300] for _, _, b in res]
    carpeta = estudio.CONFIG.parent
    assert (carpeta / 'plantilla.dxf').read_bytes() == cuerpo
    monkeypatch.setattr(panel, 'TOPE', 1000)
    codigo, _, respuesta = _pedir(base + '/api/estudio/plantilla', cuerpo)
    assert codigo == 413 and 'MB' in json.loads(respuesta)['error']
    assert not list(carpeta.glob('_subida*'))


def test_cajetin_de_la_vivienda(tmp_path):
    import ipad
    datos = tmp_path / 'datos'
    ident = _escaneo(datos)
    v = panel.vivienda(datos, ident)
    assert v['cajetin'] == {'promotor': '', 'referencia': '', 'direccion': 'Piso inventado'}   # sin tocar: el nombre
    v = panel.guardar_cajetin(datos, ident, {'promotor': '  Promotora   Ñandú ', 'direccion': ''})
    assert v['cajetin'] == {'promotor': 'Promotora Ñandú', 'referencia': '', 'direccion': ''}
    assert panel.guardar_cajetin(datos, ident, {'referencia': 'R-1'})['cajetin']['promotor'] == 'Promotora Ñandú'
    respuestas_antes = json.loads((datos / ident / 'estado.json').read_text(encoding='utf-8'))['respuestas']
    assert respuestas_antes == respuestas()                           # el cajetín no toca las medidas
    for malo, palabra in [({'fecha': 'hoy'}, 'no es un campo'), ({'promotor': 3}, 'texto'),
                          ({'promotor': 'x' * 201}, 'largo')]:
        with pytest.raises(panel.ErrorPanel, match=palabra):
            panel.guardar_cajetin(datos, ident, malo)
    for malo in ['x', ['promotor']]:
        with pytest.raises(panel.ErrorPanel, match='campos'):
            panel.guardar_cajetin(datos, ident, malo)
    assert panel.guardar_cajetin(datos, ident, {'promotor': 'A' + chr(0) + 'B' + chr(9) + 'C'})['cajetin']['promotor'] == 'A B C'
    for ident_malo in ['', '..', 'piso/ipad/no-existe', 3, None]:
        with pytest.raises(panel.ErrorPanel, match='escaneo'):
            panel.guardar_cajetin(datos, ident_malo, {'promotor': 'x'})
    assert ipad.cajetin(json.loads((datos / ident / 'estado.json').read_text(encoding='utf-8')))['referencia'] == 'R-1'


def test_sacar_planos_guarda_antes_el_cajetin(tmp_path, config, monkeypatch):
    import ipad
    crear(tmp_path / 'tal-cual.dxf')
    panel.subir_plantilla(tmp_path / 'tal-cual.dxf', config)
    datos = tmp_path / 'datos'
    ident = _escaneo(datos)
    vistos = []
    monkeypatch.setattr(ipad, 'planos', lambda d, i, conf: vistos.append(ipad.cajetin(ipad._estado(d / i))) or {})
    panel.sacar_planos(datos, ident, config, cajetin={'referencia': 'EXP-9'})
    assert vistos == [{'promotor': '', 'referencia': 'EXP-9', 'direccion': 'Piso inventado'}]


def test_cajetin_y_medidas_a_la_vez(tmp_path):
    """El iPad contesta medidas mientras el estudio escribe el cajetín: no se pierde ninguna de las dos cosas."""
    from concurrent.futures import ThreadPoolExecutor
    import ipad
    datos = tmp_path / 'datos'
    ident = _escaneo(datos, resp={})
    trabajos = ([lambda i=i: ipad.responder(datos, {'id': ident, 'tarea': f't{i}', 'valor': i}) for i in range(20)]
                + [lambda i=i: panel.guardar_cajetin(datos, ident, {'referencia': f'R-{i}'}) for i in range(20)])
    with ThreadPoolExecutor(8) as ex:
        for r in [ex.submit(t) for t in trabajos]:
            r.result()
    est = json.loads((datos / ident / 'estado.json').read_text(encoding='utf-8'))
    assert est['respuestas'] == {f't{i}': i for i in range(20)} and est['cajetin']['referencia'].startswith('R-')


def test_api_cajetin(servidor):
    base, datos = servidor
    ident = _escaneo(datos)
    codigo, _, cuerpo = _pedir(base + '/api/cajetin', json_={'id': ident, 'cajetin': {'referencia': 'EXP-7'}})
    assert codigo == 200 and json.loads(cuerpo)['cajetin']['referencia'] == 'EXP-7'
    codigo, _, cuerpo = _pedir(base + '/api/cajetin', json_={'id': '../estudio', 'cajetin': {'referencia': 'x'}})
    assert codigo == 400 and 'escaneo' in json.loads(cuerpo)['error']
