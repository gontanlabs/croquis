"""Prueba de la vivienda inventada de seis estancias, sin escribir ficheros ni dibujar DXF."""

import copy

import pytest

pytest.importorskip('shapely', reason='la vivienda necesita shapely (ver requirements-ci.txt)')

from prueba_vivienda import ejecutar  # noqa: E402
from vivienda import Vivienda  # noqa: E402

TOLERANCIA = 0.005


def _prueba():
    return ejecutar(salida=lambda t: None, escribir=False)


def test_cada_estancia_cierra_a_5_mm():
    r = _prueba()
    assert len(r['vivienda'].datos['estancias']) == 6
    assert r['resumen']['estancias'][1] <= TOLERANCIA, r['resumen']
    assert r['pasos'] <= 30


def test_detecta_medida_mal_tecleada():
    viv = _prueba()['vivienda']
    datos = copy.deepcopy(viv.datos)
    # Un lado del salón tecleado con 10 cm de más (5,000 → 5,100).
    medida = next(m for m in datos['medidas'] if (m['de'], m['a']) == ('S1', 'S2'))
    medida['valor'] = round(medida['valor'] + 0.10, 3)
    malo = Vivienda(datos)
    malo.ajustar()
    sospechosas = malo._red.sospechosas()
    assert sospechosas, 'no detectó el error de tecleo'
    assert any(o.etiqueta == 'S1–S2' for o, _ in sospechosas[:3]), [(o.etiqueta, w) for o, w in sospechosas]
