"""Paso 4 con una casa inventada de dos estancias (sin datos del banco)."""

from banco.paso4 import medir_y_ajustar, rectangulo_de_paredes

CASA = {
    'salon': [(0.0, 0.0), (5.2, 0.0), (5.2, 3.9), (0.0, 3.9)],
    'dormitorio': [(5.4, 0.0), (8.9, 0.0), (8.9, 3.1), (5.4, 3.1)],
}


def test_error_menor_de_5_mm_por_estancia():
    for semilla in range(20):
        err = medir_y_ajustar(CASA, semilla)
        assert set(err) == {'salon', 'dormitorio'}
        assert max(err.values()) < 5, (semilla, err)


def test_misma_semilla_mismo_resultado():
    assert medir_y_ajustar(CASA, 7) == medir_y_ajustar(CASA, 7)
    assert medir_y_ajustar(CASA, 7) != medir_y_ajustar(CASA, 8)


def test_rectangulo_de_paredes():
    paredes = [{'n': (0.0, 1.0), 'o': 0.0, 't0': 0.0, 't1': 4.0}, {'n': (1.0, 0.0), 'o': 0.0, 't0': 0.0, 't1': 3.0}]
    r = rectangulo_de_paredes(paredes)
    assert len(r) == 4
