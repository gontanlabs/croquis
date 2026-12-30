"""Paredes torcidas del escaneo (`roomplan._enderezar`, `docs/DISENO.md` › Giro): el iPad pregunta si van en diagonal,
rectas o no existen, y la planta y el ajuste lo aplican.

El piso de `test_fase1` (sin datos de nadie), con el tabique entre el salón y el dormitorio partido como lo hace a veces
RoomPlan junto a una puerta: un tramo en x = 5,05, otro en x = 5,20 y entre los dos uno torcido 14° con la puerta. La
casa de verdad tiene el tabique recto en x = 5,05.
"""
import numpy as np
import pytest

pytest.importorskip('shapely', reason='necesita shapely (ver requirements-ci.txt)')

import fase1  # noqa: E402
import ipad  # noqa: E402
import roomplan  # noqa: E402
import test_fase1 as base  # noqa: E402

TRAMOS = {'tab-v': ((5.05, 0.0), (5.05, 2.0)), 'tab-torcido': ((5.05, 2.0), (5.20, 2.6)),
          'tab-v2': ((5.20, 2.6), (5.20, 5.90))}


def escaneo(tramos=TRAMOS):
    r = base.escaneo(errores=False)
    r['walls'] = [w for w in r['walls'] if w['identifier'] != 'tab-v']
    for nombre, (a, b) in tramos.items():
        a, b = np.array(a), np.array(b)
        u = (b - a) / np.linalg.norm(b - a)
        r['walls'].append({'identifier': nombre, 'parentIdentifier': None, 'category': {'wall': {}},
                           'dimensions': [float(np.linalg.norm(b - a)), base.ALTO, 0],
                           'transform': base._transform((a + b) / 2, u, base.ALTO / 2)})
    puerta = next(d for d in r['doors'] if d['identifier'] == 'puerta-1')
    a, b = np.array(tramos['tab-torcido'][0]), np.array(tramos['tab-torcido'][1])
    u = (b - a) / np.linalg.norm(b - a)
    puerta.update({'parentIdentifier': 'tab-torcido', 'dimensions': [0.50, 2.03, 0],
                   'transform': base._transform((a + b) / 2, u, 1.015)})
    return r


def _torcidas(pl):
    return [p for p in pl.paredes if roomplan.torcida(p)]


def test_el_ipad_pregunta_por_la_pared_torcida_y_sin_respuesta_se_queda():
    r = escaneo()
    pl = roomplan.importar(r)
    assert [p.ids for p in _torcidas(pl)] == [['tab-torcido']]
    t = ipad._tareas(pl, r)
    giro = [x for x in t if x['id'].startswith('giro:')]
    assert [x['id'] for x in giro] == ['giro:tab-torcido']
    assert t[0] is giro[0]                                       # lo primero: cambia las luces que se piden
    assert giro[0]['opciones'] == [roomplan.DIAGONAL, roomplan.RECTA]   # tiene una puerta: no se puede quitar
    assert len(_torcidas(roomplan.importar(r, giros={'tab-torcido': roomplan.DIAGONAL}))) == 1


def test_recta_une_los_dos_tramos_en_una_pared_con_su_puerta():
    r = escaneo()
    pl = roomplan.importar(r, giros={'tab-torcido': roomplan.RECTA})
    assert not _torcidas(pl)
    tab = next(p for p in pl.paredes if 'tab-torcido' in p.ids)
    assert set(tab.ids) == {'tab-v', 'tab-torcido', 'tab-v2'}
    media = (5.05 * 2.0 + 5.20 * 3.3) / 5.3
    assert tab.a[0] == pytest.approx(media, abs=1e-6) and tab.b[0] == pytest.approx(media, abs=1e-6)
    assert tab.salto == pytest.approx(0.15)
    assert set(pl.estancias) == set(base.VERDAD)
    assert any(p['pared'] == tab.indice for p in pl.puertas)    # la puerta, en la pared recta


def test_con_el_laser_la_pared_enderezada_va_a_su_sitio():
    r = escaneo()
    res = base.respuestas()
    res['giro:tab-torcido'] = roomplan.RECTA
    aj = fase1.ajustar(r, res)
    assert not aj['sospechosas']                                 # la luz buena no se rechaza por el salto
    m = base._medidas(roomplan.importar(r, ajuste=aj))
    for n, (lx, ly) in base.VERDAD.items():
        assert m[n][0] == pytest.approx(lx, abs=0.001), n
        assert m[n][1] == pytest.approx(ly, abs=0.001), n


def test_no_hay_pared_la_quita_y_gira_sobre_el_extremo_que_toca():
    # Un saliente torcido de 30 cm que sale del tabique hacia el salón, sin huecos
    r = base.escaneo(errores=False)
    a, b = np.array((5.05, 1.0)), np.array((4.80, 1.17))
    u = (b - a) / np.linalg.norm(b - a)
    r['walls'].append({'identifier': 'saliente', 'parentIdentifier': None, 'category': {'wall': {}},
                       'dimensions': [float(np.linalg.norm(b - a)), base.ALTO, 0],
                       'transform': base._transform((a + b) / 2, u, base.ALTO / 2)})
    pl = roomplan.importar(r)
    giro = next(x for x in ipad._tareas(pl, r) if x['id'] == 'giro:saliente')
    assert giro['opciones'] == [roomplan.DIAGONAL, roomplan.RECTA, roomplan.NO_HAY]
    sin = roomplan.importar(r, giros={'saliente': roomplan.NO_HAY})
    assert not any('saliente' in p.ids for p in sin.paredes)
    recta = roomplan.importar(r, giros={'saliente': roomplan.RECTA})
    p = next(p for p in recta.paredes if 'saliente' in p.ids)
    assert p.a[1] == pytest.approx(1.0) and p.b[1] == pytest.approx(1.0)   # horizontal, desde donde toca el tabique
    assert max(p.a[0], p.b[0]) == pytest.approx(5.05, abs=0.01)


def test_ipad_vista_aplica_la_respuesta_ya_dada(tmp_path):
    import json
    c = tmp_path / 'casa'
    c.mkdir()
    (c / 'room.json').write_text(json.dumps(escaneo()), encoding='utf-8')
    (c / 'estado.json').write_text(json.dumps({'nombre': 'casa', 'respuestas': {}}), encoding='utf-8')
    antes = ipad.vista(tmp_path, 'casa')
    assert antes['tareas'][0]['id'] == 'giro:tab-torcido'
    (c / 'estado.json').write_text(json.dumps({'nombre': 'casa', 'respuestas': {'giro:tab-torcido': roomplan.RECTA}}),
                                   encoding='utf-8')
    despues = ipad.vista(tmp_path, 'casa')
    assert not any(t['id'].startswith('giro:') for t in despues['tareas'])
    assert despues['hechas'] == 1


def test_no_hay_pared_entre_dos_tramos_no_vuelve_como_puente():
    # El tabique partido sin puerta, con los tramos a 43 cm (menos que el puente más largo): el tramo torcido une dos
    # paralelas y, quitado, el puente no debe volver a ponerlo
    r = escaneo({'tab-v': ((5.05, 0.0), (5.05, 2.0)), 'tab-torcido': ((5.05, 2.0), (5.20, 2.4)),
                 'tab-v2': ((5.20, 2.4), (5.20, 5.90))})
    r['doors'] = [d for d in r['doors'] if d['parentIdentifier'] != 'tab-torcido']
    giro = next(x for x in ipad._tareas(roomplan.importar(r), r) if x['id'] == 'giro:tab-torcido')
    assert roomplan.NO_HAY in giro['opciones']
    sin = roomplan.importar(r, giros={'tab-torcido': roomplan.NO_HAY})
    assert not _torcidas(sin)
    assert not any(x['id'].startswith('giro:') for x in ipad._tareas(sin, r))


def test_la_diagonal_de_dos_tramos_seguidos_tambien_se_pregunta():
    r = base.escaneo(errores=False)
    a = np.array((5.05, 1.0))
    u = np.array((np.cos(np.radians(150)), np.sin(np.radians(150))))
    for i, nombre in enumerate(('diag-1', 'diag-2')):
        p, q = a + u * 0.6 * i, a + u * 0.6 * (i + 1)
        r['walls'].append({'identifier': nombre, 'parentIdentifier': None, 'category': {'wall': {}},
                           'dimensions': [0.6, base.ALTO, 0], 'transform': base._transform((p + q) / 2, u, base.ALTO / 2)})
    pl = roomplan.importar(r)
    tor = _torcidas(pl)
    assert [sorted(p.ids) for p in tor] == [['diag-1', 'diag-2']]
    assert [x['id'] for x in ipad._tareas(pl, r) if x['id'].startswith('giro:')] == ['giro:diag-1']
    assert not _torcidas(roomplan.importar(r, giros={'diag-1': roomplan.RECTA}))


def test_ipad_cuenta_el_giro_contestado_sin_pasarse(tmp_path):
    import json
    c = tmp_path / 'casa'
    c.mkdir()
    (c / 'room.json').write_text(json.dumps(escaneo()), encoding='utf-8')
    (c / 'estado.json').write_text(json.dumps({'nombre': 'casa', 'respuestas': {}}), encoding='utf-8')
    antes = ipad.vista(tmp_path, 'casa')
    res = {t['id']: (roomplan.RECTA if t['id'].startswith('giro:') else 'No' if t['tipo'] == 'opcion' else 1.0)
           for t in antes['tareas']}
    (c / 'estado.json').write_text(json.dumps({'nombre': 'casa', 'respuestas': res}), encoding='utf-8')
    despues = ipad.vista(tmp_path, 'casa')
    assert despues['hechas'] <= despues['total']
