"""La cuenta de medidas de láser del paso 4: dos por estancia, doce en la vivienda inventada."""

import pytest

pytest.importorskip('shapely', reason='prueba_vivienda necesita shapely (ver requirements-ci.txt)')

from medidas_por_estancia import medidas_por_estancia, tabla  # noqa: E402


def test_dos_medidas_por_estancia_y_doce_en_total():
    m = medidas_por_estancia()
    assert len(m) == 6
    assert all(len(v) == 2 for v in m.values()), m
    assert sum(len(v) for v in m.values()) == 12


def test_la_tabla_incluye_el_total():
    assert tabla(medidas_por_estancia()).splitlines()[-1].endswith('12')
