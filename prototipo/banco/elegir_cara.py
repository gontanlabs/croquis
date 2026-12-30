"""Elegir la cara real de una pared entre varias candidatas (descarta reflejos de espejos o cristales)."""
from __future__ import annotations

from banco.continuidad import es_continua


def elegir_cara(candidatas, suelo, techo):
    """Devuelve la candidata continua más exterior, o None si ninguna lo es.

    candidatas: lista de dicts con "distancia" (al esqueleto de la pared, m; mayor = más exterior) y "puntos" (N×3).
    """
    validas = [c for c in candidatas if es_continua(c["puntos"], suelo, techo)]
    return max(validas, key=lambda c: c["distancia"], default=None)
