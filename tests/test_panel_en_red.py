"""El panel en la red del estudio, con llave (spec `docs/specs/panel-en-red.md`): sin llave no se entra desde otro
equipo, el enlace con llave deja la cookie, y ninguna otra web puede mandar peticiones al servidor."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import estudio
import servidor as srv


class _SinRedirigir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_abrir = urllib.request.build_opener(_SinRedirigir).open


@pytest.fixture
def base(tmp_path, monkeypatch):
    monkeypatch.setattr(estudio, 'CONFIG', tmp_path / 'estudio' / 'estudio.json')
    datos = tmp_path / 'datos'
    datos.mkdir()
    monkeypatch.setattr(srv, 'DATOS', datos)
    s = ThreadingHTTPServer(('127.0.0.1', 0), srv.Manejador)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{s.server_address[1]}'
    s.shutdown()


@pytest.fixture
def en_red(base, monkeypatch):
    monkeypatch.setattr(srv.Manejador, 'LLAVE', 'llave-de-prueba_123')
    return base


def _pedir(url, cuerpo=None, **cabeceras):
    pedido = urllib.request.Request(url, data=cuerpo, headers=cabeceras, method='POST' if cuerpo is not None else 'GET')
    try:
        with _abrir(pedido) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


DESDE_LA_RED = {'Host': '192.168.1.50:8765'}           # otro equipo: la dirección no es la de este


def test_sin_llave_la_pagina_de_la_llave(en_red):
    codigo, cab, cuerpo = _pedir(en_red + '/api/viviendas', **DESDE_LA_RED)
    assert codigo == 401 and 'text/html' in cab['Content-Type']
    assert 'Falta la llave' in cuerpo.decode('utf-8') and 'Para entrar' in cuerpo.decode('utf-8')


def test_llave_falsa_no_entra(en_red):
    codigo, cab, cuerpo = _pedir(en_red + '/panel?llave=otra', **DESDE_LA_RED)
    assert codigo == 401 and 'Set-Cookie' not in cab and 'no es la de este' in cuerpo.decode('utf-8')
    codigo, _, _ = _pedir(en_red + '/api/viviendas', Cookie=f'{srv.COOKIE}=otra', **DESDE_LA_RED)
    assert codigo == 401


def test_enlace_con_llave_deja_la_cookie_y_vuelve_sin_ella(en_red):
    codigo, cab, _ = _pedir(en_red + '/ipad.html?id=piso%2Fipad%2F1&llave=llave-de-prueba_123', **DESDE_LA_RED)
    assert codigo == 302 and cab['Location'] == '/ipad.html?id=piso%2Fipad%2F1'
    galleta = cab['Set-Cookie']
    assert galleta.startswith(f'{srv.COOKIE}=llave-de-prueba_123;') and 'HttpOnly' in galleta
    assert 'SameSite=Lax' in galleta
    codigo, _, cuerpo = _pedir(en_red + '/api/viviendas', Cookie=f'{srv.COOKIE}=llave-de-prueba_123',
                               **DESDE_LA_RED)
    assert codigo == 200 and json.loads(cuerpo) == []


def test_en_red_este_equipo_entra_sin_llave(en_red):
    codigo, _, _ = _pedir(en_red + '/api/viviendas', Host='localhost:8765')
    assert codigo == 200


def test_otra_web_no_cambia_el_estudio(base):
    """Una web cualquiera abierta en el navegador del estudio manda un POST: 403 y `estudio.json` igual."""
    cuerpo = json.dumps({'altura_texto': 0.5}).encode()
    codigo, _, _ = _pedir(base + '/api/estudio', cuerpo, Origin='https://web-cualquiera.example')
    assert codigo == 403 and not estudio.CONFIG.exists()
    codigo, _, _ = _pedir(base + '/api/estudio', cuerpo, Origin='null')
    assert codigo == 403 and not estudio.CONFIG.exists()


def test_el_propio_panel_si(base):
    host = base.removeprefix('http://')
    codigo, _, _ = _pedir(base + '/api/estudio', json.dumps({'altura_texto': 'x'}).encode(), Origin=base)
    assert codigo == 400                                       # pasa la puerta; lo para la validación de siempre
    codigo, _, _ = _pedir(base + '/api/viviendas', Host=host)
    assert codigo == 200


def test_sin_red_solo_la_direccion_de_este_equipo(base):
    """Un dominio que apunta a 127.0.0.1 (el truco para leer el servidor desde otra web) no pasa."""
    codigo, _, _ = _pedir(base + '/api/viviendas', Host='dominio-trampa.example:8765')
    assert codigo == 403
    codigo, _, _ = _pedir(base + '/api/viviendas?llave=lo-que-sea', **DESDE_LA_RED)
    assert codigo == 403


def test_la_llave_se_crea_una_vez(tmp_path):
    primera = srv.llave(tmp_path / 'estudio')
    assert len(primera) >= 20 and (tmp_path / 'estudio' / 'llave.txt').is_file()
    assert srv.llave(tmp_path / 'estudio') == primera
    (tmp_path / 'estudio' / 'llave.txt').unlink()
    assert srv.llave(tmp_path / 'estudio') != primera


def test_cookie_rara_de_otra_web_no_estropea_la_llave(en_red):
    """Otra web del mismo equipo (otro puerto) deja una cookie que SimpleCookie no entiende: la llave sigue valiendo."""
    galletas = f'prefs={{"tema":"oscuro"}}; {srv.COOKIE}=llave-de-prueba_123'
    codigo, _, _ = _pedir(en_red + '/api/viviendas', Cookie=galletas, **DESDE_LA_RED)
    assert codigo == 200


def test_el_formulario_vuelve_a_la_misma_pagina(en_red):
    """En el iPad sin cookie, `ipad.html?id=…` pide la llave; el formulario conserva el `id`."""
    import re
    codigo, _, cuerpo = _pedir(en_red + '/ipad.html?id=piso%2Fipad%2F1', **DESDE_LA_RED)
    pagina = cuerpo.decode('utf-8')
    assert codigo == 401 and re.search(r'<input type="hidden" name="id" value="piso/ipad/1">', pagina)
    codigo, cab, _ = _pedir(en_red + '/ipad.html?id=piso%2Fipad%2F1&llave=llave-de-prueba_123', **DESDE_LA_RED)
    assert codigo == 302 and cab['Location'] == '/ipad.html?id=piso%2Fipad%2F1'


def test_un_get_no_deja_carpetas(base, tmp_path):
    codigo, _, cuerpo = _pedir(base + '/api/datos?nombre=basura')
    assert codigo == 200 and json.loads(cuerpo) is None and not (tmp_path / 'datos' / 'basura').exists()
