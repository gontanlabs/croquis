"""Veredicto de prototipo/prueba_casa.py con un plano y medidas de láser inventados (sin datos reales ni red)."""

import importlib
import re
import sys
import types

import pytest


@pytest.fixture
def prueba_casa(monkeypatch):
    # roomplan necesita shapely, que el veredicto no usa (el plano se inventa aquí): se sustituye por un módulo vacío
    # solo durante cada test, y se olvida también prueba_casa para que no quede importado con el módulo falso.
    monkeypatch.setitem(sys.modules, 'roomplan', types.ModuleType('roomplan'))
    monkeypatch.delitem(sys.modules, 'prueba_casa', raising=False)
    modulo = importlib.import_module('prueba_casa')
    yield modulo
    sys.modules.pop('prueba_casa', None)


def _rect(x0, y0, x1, y1):
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(c[i], c[(i + 1) % 4], abs(c[(i + 1) % 4][0] - c[i][0]) + abs(c[(i + 1) % 4][1] - c[i][1])) for i in range(4)]


def _plano_inventado():
    # El iPad ve A de 4,25 x 3,00 (real 4,00 x 3,00) y B de 3,00 x 2,50 (exacta).
    return {
        'A': (_rect(0, 0, 4.25, 3.0), (0, 0, 4.25, 3.0)),
        'B': (_rect(5, 0, 8.0, 2.5), (5, 0, 8.0, 2.5)),
    }


def _veredicto(prueba_casa, monkeypatch, tmp_path, capsys, medidas):
    (tmp_path / 'medidas.txt').write_text(medidas, encoding='utf-8')
    monkeypatch.setattr(prueba_casa, 'SALIDA', tmp_path)
    monkeypatch.setattr(prueba_casa, 'estancias', _plano_inventado)
    prueba_casa.veredicto()
    return capsys.readouterr().out


def test_veredicto_error_solo_ipad_y_con_dos_luces(prueba_casa, monkeypatch, tmp_path, capsys):
    # Paredes 1-4 = A (láser: 4,00 / 3,00 / 4,00 / 3,00), 5-8 = B; luces de A a 4,00 y 3,00.
    medidas = '1: 4,00\n2: 3,00\n3: 4,00\n4: 3,00\n5: 3,00\n6: 2,50\n7: 3,00\n8: 2,50\nL-A-x: 4,00\nL-A-y: 3,00\nL-B-x: 3,00\nL-B-y: 2,50\n'
    salida = _veredicto(prueba_casa, monkeypatch, tmp_path, capsys, medidas)
    fila_a = next(f for f in salida.splitlines() if f.startswith('A '))
    assert 'iPad   +500 mm' in fila_a      # solo iPad: 2 × 0,25 m de más
    assert re.search(r'iPad \+ 2 láser\s+[+-]0 mm', fila_a)   # con las 2 luces, ±0 (el redondeo puede dar -0)
    assert 'Estancias completas: 2. Perímetro bajo 10 cm: solo iPad 1/2; iPad + 2 medidas de láser 2/2.' in salida


def test_veredicto_avisa_si_falta_una_medida(prueba_casa, monkeypatch, tmp_path, capsys):
    # A sin las luces: avisa. B sin la pared 8: no entra en el veredicto.
    medidas = '1: 4,00\n2: 3,00\n3: 4,00\n4: 3,00\n5: 3,00\n6: 2,50\n7: 3,00\n'
    salida = _veredicto(prueba_casa, monkeypatch, tmp_path, capsys, medidas)
    assert '(faltan las luces)' in salida
    assert not any(f.startswith('B ') for f in salida.splitlines())
    assert 'Estancias completas: 1.' in salida
