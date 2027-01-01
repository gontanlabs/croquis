"""Ficha de la revisión con un resumen inventado."""

import json

from banco.revision import casas_medidas, ficha, porcentaje_global

RESUMEN = {
    'a': {'paso3': {'con_cara': 10, 'dentro_2cm': 0.99}, 'variantes': {'base': {}}},
    'b': {'paso3': {'con_cara': 30, 'dentro_2cm': 0.79}, 'variantes': {'base': {}}},
    'c': {'error': 'sin nubes'},
    'd': {'error': 'sin nubes'},
    'e': {'error': 'otro'},
}


def test_porcentaje_ponderado():
    filas = casas_medidas(RESUMEN)
    assert [f['casa'] for f in filas] == ['a', 'b']
    assert abs(porcentaje_global(filas) - 0.84) < 1e-9


def test_ficha_sin_ficheros_de_paredes(tmp_path):
    t = ficha(RESUMEN, tmp_path)
    assert '84.0 % frente al objetivo del 95 %' in t
    assert 'faltan 11.0 puntos' in t
    assert 'peor parada: b (79 %)' in t
    assert 'mejor parada: a (99 %)' in t
    assert 'sin nubes (2 casa(s))' in t


def test_motivo_por_grupos_de_pared(tmp_path):
    (tmp_path / 'a').mkdir()
    (tmp_path / 'a' / 'paso3.json').write_text(json.dumps(
        [{'error_mm': [30, 0, 0]}, {'error_mm': [40, 0, 0]}, {'error_mm': [-30, 0, 0]}, {'error_mm': [1, 0, 0]}]))
    assert '«dentro» (2 de 3' in ficha(RESUMEN, tmp_path)


def test_aviso_de_paredes_sin_cara():
    resumen = {'a': {'paso3': {'paredes_probadas': 12, 'con_cara': 10, 'dentro_2cm': 0.9}},
               'b': {'paso3': {'paredes_probadas': 30, 'con_cara': 25, 'dentro_2cm': 0.8}},
               'c': {'paso3': {'con_cara': 5, 'dentro_2cm': 0.9}},  # sin paredes_probadas: no falla
               'd': 'raro'}
    assert '7 paredes sin cara excluidas de 42 probadas' in ficha(resumen, None)
    assert 'sin cara' not in ficha({'a': {'paso3': {'con_cara': 5, 'dentro_2cm': 0.9}}}, None)


def test_valores_que_no_son_dict_no_rompen_el_motivo(tmp_path):
    assert 'sin nubes' in ficha({'x': 'raro', 'y': {'error': 'sin nubes'}}, tmp_path)


def test_resumen_vacio():
    t = ficha({}, None)
    assert 'sin casas medidas' in t and 'sin motivos' in t
