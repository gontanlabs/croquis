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
    # Un lado del salón tecleado con 50 cm de más (5,000 → 5,500).
    medida = next(m for m in datos['medidas'] if (m['de'], m['a']) == ('S1', 'S2'))
    medida['valor'] = round(medida['valor'] + 0.50, 3)
    # La obra deformada ya deja alguna sospecha leve (tabiques que no son del todo paralelos).
    base = max((w for _, w in viv._red.sospechosas()), default=0.0)
    malo = Vivienda(datos)
    malo.ajustar()
    # Con el error, el ajuste lo delata (a través de las caras paralelas de los tabiques que ese lado desplaza)
    # con un residuo claramente mayor.
    peor = max((w for _, w in malo._red.sospechosas()), default=0.0)
    assert peor > 2 * base, (base, peor)
