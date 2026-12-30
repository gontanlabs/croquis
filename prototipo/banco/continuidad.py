"""Continuidad vertical de una cara de pared candidata (para no irse a superficies vistas por cristales o espejos)."""
from __future__ import annotations

import numpy as np


def es_continua(puntos, suelo, techo, margen=0.30, corte_max=0.50):
    """True si la cara tiene puntos desde cerca del suelo hasta cerca del techo, sin cortes verticales grandes.

    puntos: N×3 (z vertical) o N alturas; suelo/techo: cotas z en m; margen: cuánto pueden quedar los extremos
    lejos del suelo/techo; corte_max: hueco vertical máximo permitido entre puntos consecutivos (m).
    """
    p = np.asarray(puntos, dtype=float)
    z = np.sort(p[:, 2] if p.ndim == 2 else p)
    if z.size < 2:
        return False
    if z[0] > suelo + margen or z[-1] < techo - margen:
        return False
    return bool(np.diff(z).max() <= corte_max)
