"""Reparto de fallos del paso 3 con números inventados."""

import json

from banco.fallos_paso3 import clasificar, informe, por_variante, repartir


def test_clasificar():
    assert clasificar([5, -10, 12]) is None
    assert clasificar([5, 30, 12]) == 'dentro'
    assert clasificar([-5, -30, 12]) == 'fuera'
    assert clasificar([5, -90, 30]) == 'grandes'
    assert clasificar([5, 90, 30]) == 'grandes'
    assert clasificar([]) is None


def test_repartir_ignora_paredes_sin_cara():
    ps = [{'error_mm': [1, 2, 3]}, {'error_mm': [25, 0, 0]}, {'error_mm': [-25, 0, 0]},
          {'error_mm': [0, 100, 0]}, {'resultado': 'sin cara'}]
    assert repartir(ps) == {'dentro': 1, 'fuera': 1, 'grandes': 1, 'bien': 1}


def test_por_variante_lee_los_ficheros_de_cada_casa(tmp_path):
    (tmp_path / '1').mkdir()
    (tmp_path / '1' / 'paso3.json').write_text(json.dumps([{'error_mm': [30, 0, 0]}, {'error_mm': [1, 1, 1]}]))
    (tmp_path / '1' / 'paso3_sesgo.json').write_text(json.dumps([{'error_mm': [-30, 0, 0]}]))
    resumen = {'1': {'variantes': {'base': {}, 'sesgo': {}, 'ambas': {}}}, '2': {'error': 'x'}}
    t = por_variante(resumen, tmp_path)
    assert t['base'] == {'dentro': 1, 'fuera': 0, 'grandes': 0, 'bien': 1}
    assert t['sesgo']['fuera'] == 1
    assert 'ambas' not in t
    assert 'base: 2 paredes; fallan 50 %' in informe(t)
