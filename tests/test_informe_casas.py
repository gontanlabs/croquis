"""Informe por casas con tres casas inventadas."""

from banco.informe_casas import evaluar_casas, tabla_casas

CASAS = [
    {'casa': 'buena', 'paredes_probadas': 20, 'con_cara': 20, 'dentro_2cm': 0.97, 'p90_mm': 14.0},
    {'casa': 'mala', 'paredes_probadas': 20, 'con_cara': 18, 'dentro_2cm': 0.60, 'p90_mm': 41.0},
    {'casa': 'vacia', 'paredes_probadas': 5, 'con_cara': 0, 'dentro_2cm': None, 'p90_mm': None},
]


def test_orden_y_cumplimiento():
    r = evaluar_casas(CASAS)
    assert [f['casa'] for f in r] == ['vacia', 'mala', 'buena']
    assert [f['cumple'] for f in r] == [False, False, True]


def test_tabla():
    t = tabla_casas(CASAS).splitlines()
    assert len(t) == 4
    assert 'vacia' in t[1] and t[1].endswith('no')
    assert t[3].endswith('sí')
