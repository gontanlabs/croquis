"""Corrección del sesgo del sensor LiDAR del iPad: mide corto, así que se aleja cada punto del sensor.

Tabla medida (docs/DISENO.md, tres casas): unos 2 cm hasta 1 m, 2 cm de 1 a 2 m, 2,5 cm de 2 a 3 m.
"""
from __future__ import annotations

import numpy as np

# (distancia máxima en m, sesgo en m); más allá de la última, se mantiene el último.
TABLA = ((1.0, 0.020), (2.0, 0.020), (3.0, 0.025))


def sesgo_a(distancia):
    """Sesgo (m) que mide corto el sensor a esa distancia (número o array)."""
    d = np.asarray(distancia, dtype=float)
    salida = np.full(d.shape, TABLA[-1][1])
    for limite, sesgo in reversed(TABLA):
        salida = np.where(d <= limite, sesgo, salida)
    return salida


def corregir_sesgo(puntos, sensor=(0.0, 0.0, 0.0)):
    """Devuelve la nube (N×3) con cada punto alejado del sensor según su distancia. No modifica la entrada."""
    p = np.asarray(puntos, dtype=float)
    s = np.asarray(sensor, dtype=float)
    v = p - s
    d = np.linalg.norm(v, axis=-1)
    seguro = np.where(d > 0, d, 1.0)  # un punto sobre el sensor no tiene dirección: se deja donde está
    factor = np.where(d > 0, (d + sesgo_a(d)) / seguro, 1.0)
    return s + v * factor[..., None]
