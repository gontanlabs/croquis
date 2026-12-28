"""El cuadro de superficies lleva las áreas reales de cada estancia (las del polígono), no valores de ejemplo."""
import pytest

from cuadro import area_poligono, coma, filas_cuadro, textos_cuadro

# Estancias de la vivienda inventada (caras interiores, metros), las de prototipo/prueba_vivienda.py, y un tramo en L.
ESTANCIAS = {
    'SALÓN-COMEDOR': [(0, 0), (5.0, 0), (5.0, 4.6), (0, 4.6)],
    'COCINA': [(5.1, 0), (10.4, 0), (10.4, 3.2), (5.1, 3.2)],
    'PASILLO': [(5.1, 3.3), (6.3, 3.3), (6.3, 7.6), (5.1, 7.6)],
    'BAÑO': [(6.4, 3.3), (10.4, 3.3), (10.4, 5.2), (6.4, 5.2)],
    'RECIBIDOR EN L': [(0, 0), (4, 0), (4, 1), (1, 1), (1, 3), (0, 3)],
}
ESPERADAS = {'SALÓN-COMEDOR': 23.0, 'COCINA': 16.96, 'PASILLO': 5.16, 'BAÑO': 7.6, 'RECIBIDOR EN L': 6.0}


def test_area_igual_a_la_del_poligono():
    filas = dict(filas_cuadro(ESTANCIAS))
    assert set(filas) == set(ESTANCIAS)
    for nom, area in filas.items():
        assert area == pytest.approx(ESPERADAS[nom], abs=1e-9)


def test_area_no_depende_del_sentido_ni_del_cierre():
    cuadrado = [(0, 0), (2, 0), (2, 3), (0, 3)]
    assert area_poligono(cuadrado) == area_poligono(cuadrado[::-1]) == area_poligono(cuadrado + [cuadrado[0]]) == 6


def test_cuadro_con_valores_reales_y_total():
    textos = dict(textos_cuadro(ESTANCIAS))
    for nom, esperada in ESPERADAS.items():
        assert textos[nom] == coma(esperada) + ' m²'
    assert textos['TOTAL'] == coma(sum(ESPERADAS.values())) + ' m²'


def test_igual_que_shapely():
    shapely = pytest.importorskip('shapely.geometry')
    for nom, pts in ESTANCIAS.items():
        assert area_poligono(pts) == pytest.approx(shapely.Polygon(pts).area, abs=1e-9), nom
