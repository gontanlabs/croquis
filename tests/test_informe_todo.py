"""«todo.py --informe»: tablas por casa y, al final, reparto de paredes que fallan (datos inventados)."""

import json

from banco.todo import informe


def test_informe_incluye_reparto_de_fallos(tmp_path):
    (tmp_path / '1').mkdir()
    (tmp_path / '1' / 'paso3.json').write_text(json.dumps(
        [{'error_mm': [30, 0, 0]}, {'error_mm': [1, 1, 1]}, {'error_mm': [0, -100, 0]}, {'error_mm': [-25, 0, 0]}]))
    resumen = {'1': {'variantes': {'base': {'casa': '1', 'paredes_probadas': 4, 'con_cara': 4,
                                            'dentro_2cm': 0.25, 'p90_mm': 40.0}}}}
    texto = informe(resumen, tmp_path)
    assert '## base' in texto
    assert '## Paredes que fallan' in texto
    assert 'base: 4 paredes; fallan 75 % → dentro 1, fuera 1, grandes 1, bien 1' in texto
    assert texto.index('## base') < texto.index('## Paredes que fallan')


def test_informe_sin_carpeta_no_trae_reparto():
    assert 'Paredes que fallan' not in informe({})
