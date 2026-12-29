"""Prueba de la vivienda inventada de seis estancias, sin escribir ficheros ni dibujar DXF."""

import copy
import itertools
import math

import pytest

pytest.importorskip('shapely', reason='la vivienda necesita shapely (ver requirements-ci.txt)')

from prueba_vivienda import ejecutar, generar  # noqa: E402
from vivienda import Vivienda  # noqa: E402

TOLERANCIA = 0.005
UMBRAL = 3.0     # el de Red.sospechosas()


def _prueba():
    return ejecutar(salida=lambda t: None, escribir=False)


def test_cada_estancia_cierra_a_5_mm():
    r = _prueba()
    viv = r['vivienda']
    assert len(viv.datos['estancias']) == 6
    assert r['resumen']['estancias'][1] <= TOLERANCIA, r['resumen']
    assert r['pasos'] <= 30
    # Cierre real: contra el piso inventado (mismas semillas), distancia a distancia dentro de cada estancia.
    real = generar()[1]
    for nombre, e in viv.datos['estancias'].items():
        err = max(abs(math.dist(viv.p[a], viv.p[b]) - math.dist(real[a], real[b]))
                  for a, b in itertools.combinations(e['esquinas'], 2))
        assert err <= TOLERANCIA, (nombre, err)


def test_detecta_medida_mal_tecleada():
    viv = _prueba()['vivienda']
    datos = copy.deepcopy(viv.datos)
    # Una diagonal del dormitorio 1 tecleada con 50 cm de más. (Un lado del salón no sirve: lo absorben las caras
    # paralelas de los tabiques, y la sospecha más alta cae en ellas, no en la medida alterada.)
    medida = next(m for m in datos['medidas'] if (m['de'], m['a']) == ('D1-1', 'D1-3'))
    medida['valor'] = round(medida['valor'] + 0.50, 3)
    malo = Vivienda(datos)
    malo.ajustar()
    sospechosas = malo._red.sospechosas(UMBRAL)
    assert sospechosas, 'no detectó el error de tecleo'
    obs, residuo = sospechosas[0]
    assert obs.etiqueta == 'D1-1–D1-3', [(o.etiqueta or o.tipo, float(w)) for o, w in sospechosas]
    assert residuo > UMBRAL, residuo
