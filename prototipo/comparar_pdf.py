"""Compara dos PDF de una hoja (el de ezdxf y el de AutoCAD): los pasa a imagen y mide cuánto de lo dibujado en uno
cae sobre lo dibujado en el otro, con una holgura de unos píxeles (`docs/specs/pdf-sin-autocad.md` › «Terminado
cuando»: 95 % en los dos sentidos, 2 px a 100 ppp, 0,5 mm).

    python comparar_pdf.py a.pdf b.pdf [--png diferencias.png]
"""
from __future__ import annotations

import sys

import numpy as np


def tinta(pdf, ppp: int = 100, umbral: int = 240) -> np.ndarray:
    """Lo dibujado de la primera página: los píxeles más oscuros que `umbral` (0–255, en gris). Alto a propósito: los
    trazos de 0 mm (los más finos, como el marco de las ventanas) salen en gris claro, hacia 200, al pasarlos a imagen."""
    import pymupdf
    with pymupdf.open(pdf) as doc:
        pix = doc[0].get_pixmap(dpi=ppp, colorspace=pymupdf.csGRAY, alpha=False)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    return img < umbral


def _dilatar(m: np.ndarray, r: int) -> np.ndarray:
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(m, dy, axis=0), dx, axis=1)
    return out


def solape(a: np.ndarray, b: np.ndarray, holgura: int = 2) -> tuple[float, float]:
    """(parte de `a` cubierta por `b` dilatado, parte de `b` cubierta por `a` dilatado), de 0 a 1. Las dos imágenes,
    del mismo papel: un píxel de diferencia por el redondeo del tamaño a puntos, no más."""
    if abs(a.shape[0] - b.shape[0]) > 3 or abs(a.shape[1] - b.shape[1]) > 3:
        raise ValueError(f'papeles distintos: {a.shape} y {b.shape} píxeles')
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    a, b = a[:h, :w], b[:h, :w]
    da, db = _dilatar(a, holgura), _dilatar(b, holgura)
    return (float((a & db).sum() / max(a.sum(), 1)), float((b & da).sum() / max(b.sum(), 1)))


def png_diferencias(a: np.ndarray, b: np.ndarray, ruta, holgura: int = 2) -> None:
    """Negro lo que coincide; rojo lo que solo está en `a`; azul lo que solo está en `b`."""
    import pymupdf
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    a, b = a[:h, :w], b[:h, :w]
    img = np.full((h, w, 3), 255, np.uint8)
    img[a | b] = (0, 0, 0)
    img[a & ~_dilatar(b, holgura)] = (230, 0, 0)
    img[b & ~_dilatar(a, holgura)] = (0, 0, 230)
    pymupdf.Pixmap(pymupdf.csRGB, w, h, img.tobytes(), False).save(str(ruta))


if __name__ == '__main__':
    args = sys.argv[1:]
    png = None
    if '--png' in args:
        i = args.index('--png')
        png = args[i + 1]
        del args[i:i + 2]
    ta, tb = tinta(args[0]), tinta(args[1])
    ab, ba = solape(ta, tb)
    print(f'{ab:.1%} de lo de A cae sobre B; {ba:.1%} de lo de B cae sobre A')
    if png:
        png_diferencias(ta, tb, png)
