"""Paso 4 con una casa inventada de dos estancias (sin datos del banco)."""

import math

import numpy as np

from banco.paso4 import medir_y_ajustar, probar, rectangulo_de_paredes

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
    lados = sorted(round(math.dist(r[i], r[(i + 1) % 4]), 6) for i in range(4))
    assert lados == [3.0, 3.0, 4.0, 4.0]
    assert math.isclose(math.dist(r[0], r[2]), 5.0)


def test_probar_con_faro_inventado(tmp_path):
    # sala de 4 x 3 m, paredes de 2,5 m de alto (Y arriba), puntos cada 2 cm
    rng = np.random.default_rng(1)
    t = np.arange(0, 4, 0.02)
    s = np.arange(0, 3, 0.02)
    lados = [np.c_[t, np.zeros_like(t)], np.c_[t, np.full_like(t, 3.0)],
             np.c_[np.zeros_like(s), s], np.c_[np.full_like(s, 4.0), s]]
    xz = np.vstack(lados)
    pts = np.vstack([np.c_[xz[:, 0], np.full(len(xz), h), xz[:, 1]] for h in np.arange(0, 2.5, 0.05)])
    pts += rng.normal(0, 0.001, pts.shape)
    np.save(tmp_path / 'faro.npy', pts.astype(np.float32))
    err = probar(tmp_path)
    assert list(err) == [tmp_path.name]
    assert err[tmp_path.name] < 5
