"""Cuadro de superficies: áreas útiles de cada estancia calculadas de su polígono (sin dependencias)."""
from __future__ import annotations


def area_poligono(pts) -> float:
    """Área (m²) de un polígono por la fórmula de Gauss; vale en cualquier sentido de giro."""
    pts = list(pts)
    if len(pts) > 1 and tuple(pts[0]) == tuple(pts[-1]):
        pts = pts[:-1]
    s = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        s += x1 * y2 - x2 * y1
    return abs(s) / 2


def coma(v: float) -> str:
    return f'{v:.2f}'.replace('.', ',')


def filas_cuadro(estancias: dict) -> list[tuple[str, float]]:
    """(nombre, área útil) de cada estancia. `estancias`: nombre → lista de vértices (x, y)."""
    return [(nom, area_poligono(pts)) for nom, pts in estancias.items()]


def textos_cuadro(estancias: dict) -> list[tuple[str, str | None]]:
    """Líneas del cuadro: título, una por estancia y el total, como (nombre, valor en «0,00 m²»)."""
    filas = filas_cuadro(estancias)
    out: list[tuple[str, str | None]] = [('SUPERFICIES ÚTILES', None)]
    out += [(n, coma(a) + ' m²') for n, a in filas]
    out.append(('TOTAL', coma(sum(a for _, a in filas)) + ' m²'))
    return out
