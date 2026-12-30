"""Elección de la cara de pared con candidatas inventadas."""

import numpy as np

from banco.elegir_cara import elegir_cara


def _cara(distancia, z):
    y = np.linspace(0, 1, len(z))
    return {"distancia": distancia, "puntos": np.column_stack([np.full(len(z), distancia), y, z])}


def test_gana_la_real_aunque_el_espejo_este_mas_afuera():
    real = _cara(0.10, np.linspace(0.0, 2.5, 60))
    espejo = _cara(0.45, np.linspace(1.0, 1.6, 20))
    assert elegir_cara([espejo, real], suelo=0.0, techo=2.5) is real


def test_entre_continuas_gana_la_mas_exterior():
    a = _cara(0.10, np.linspace(0.0, 2.5, 60))
    b = _cara(0.20, np.linspace(0.0, 2.5, 60))
    assert elegir_cara([a, b], suelo=0.0, techo=2.5) is b


def test_ninguna_continua_devuelve_none():
    assert elegir_cara([_cara(0.4, np.linspace(1.0, 1.6, 20))], suelo=0.0, techo=2.5) is None
