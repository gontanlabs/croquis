"""La opción `continua` de caras_de_pared descarta un reflejo (más exterior que la pared, pero a trozos)."""
import numpy as np

from detectar import caras_de_pared


def _nube(con_reflejo):
    """Pared en y = 0 de 4 m (estancia en y > 0), techo a 2,5 m; un espejo deja puntos en y = -0,30 entre 1 y 1,6 m."""
    rng = np.random.default_rng(0)
    pared = np.c_[rng.uniform(0, 4, 30000), rng.normal(0, 0.003, 30000), rng.uniform(0.15, 2.45, 30000)]
    suelo = np.c_[rng.uniform(0, 4, 20000), rng.uniform(0.2, 1.0, 20000), np.full(20000, 0.02)]
    partes = [pared, suelo]
    if con_reflejo:
        partes.append(np.c_[rng.uniform(0, 4, 30000), rng.normal(-0.30, 0.003, 30000), rng.uniform(1.0, 1.6, 30000)])
    return np.vstack(partes)


def _cara(Q, continua):
    caras = caras_de_pared((0, 0.05), (4, 0.05), Q, techo=2.5, continua=continua)
    return caras[1]['c0'] + 0.05                 # posición de la cara en y (la recta va en y = 0,05)


def test_sin_reflejo_las_dos_opciones_dan_la_pared():
    Q = _nube(False)
    assert abs(_cara(Q, False)) < 0.01 and abs(_cara(Q, True)) < 0.01


def test_con_reflejo_la_opcion_continua_se_queda_con_la_pared():
    Q = _nube(True)
    assert abs(_cara(Q, False) + 0.30) < 0.01      # sin la opción, se va al reflejo
    assert abs(_cara(Q, True)) < 0.01
