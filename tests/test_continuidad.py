"""Continuidad de una cara de pared con nubes inventadas."""

import numpy as np

from banco.continuidad import es_continua


def _cara(z):
    y = np.linspace(0, 1, len(z))
    return np.column_stack([np.full(len(z), 2.0), y, z])


def test_pared_entera_pasa():
    assert es_continua(_cara(np.linspace(0.0, 2.5, 60)), suelo=0.0, techo=2.5)


def test_reflejo_suelto_a_media_altura_no_pasa():
    assert not es_continua(_cara(np.linspace(1.0, 1.6, 20)), suelo=0.0, techo=2.5)
