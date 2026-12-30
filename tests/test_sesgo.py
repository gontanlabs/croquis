"""Corrección del sesgo del sensor con una pared inventada (sin datos reales)."""

import numpy as np

from banco.sesgo import corregir_sesgo, sesgo_a


def test_tabla():
    assert sesgo_a(0.5) == 0.020
    assert sesgo_a(1.5) == 0.020
    assert sesgo_a(2.5) == 0.025
    assert sesgo_a(5.0) == 0.025  # más allá de la tabla se mantiene el último


def test_punto_a_1_5_m_se_aleja_2_cm_sobre_el_rayo():
    sensor = np.array([1.0, 2.0, 0.5])
    direccion = np.array([3.0, 4.0, 0.0]) / 5.0
    p = sensor + 1.5 * direccion
    r = corregir_sesgo([p], sensor)[0]
    assert abs(np.linalg.norm(r - sensor) - 1.52) < 1e-9
    assert np.allclose((r - sensor) / np.linalg.norm(r - sensor), direccion)
    assert abs(np.linalg.norm(r - p) - 0.02) < 1e-9


def test_punto_sobre_el_sensor_no_se_mueve():
    sensor = (1.0, 2.0, 3.0)
    r = corregir_sesgo([sensor], sensor)
    assert (r == np.array([sensor])).all()


def test_pared_vista_2cm_corta_queda_a_menos_de_3mm():
    # Pared plana en x = 1,5 m, de 1 m de ancho y 2 m de alto, que el sensor (en el origen) ve 2 cm corta.
    y, z = np.meshgrid(np.linspace(-0.5, 0.5, 21), np.linspace(-1.0, 1.0, 41))
    real = np.column_stack([np.full(y.size, 1.5), y.ravel(), z.ravel()])
    d = np.linalg.norm(real, axis=1)
    vista = real * ((d - 0.02) / d)[:, None]
    antes = np.abs(vista[:, 0] - 1.5).max()
    despues = np.abs(corregir_sesgo(vista)[:, 0] - 1.5).max()
    assert antes > 0.015
    assert despues < 0.003


def test_no_modifica_la_entrada_ni_falla_en_el_sensor():
    p = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    copia = p.copy()
    r = corregir_sesgo(p)
    assert (p == copia).all()
    assert (r[0] == 0).all() and abs(r[1, 0] - 1.02) < 1e-9
