"""Ficha para la revisión del 10-02-2027 («seguir, cambiar o cerrar»): solo lee, no decide nada.

    python banco/revision.py levantamientos/arkitscenes/resumen.json

Imprime el porcentaje de paredes a 2 cm o menos frente al objetivo del 95 %, lo que falta, las casas peor y mejor
paradas y el motivo de fallo más repetido. El porcentaje es el de `paso3.resumen` (`dentro_2cm`, sobre los puntos
medidos) ponderado por paredes con cara. El motivo: el grupo de error de pared más repetido (`fallos_paso3`, si están
los `paso3*.json` junto al resumen) y, si no, el texto de `error` más repetido entre las casas que fallaron.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

try:
    from banco import fallos_paso3
except ImportError:  # ejecutado como script desde prototipo/
    import fallos_paso3

OBJETIVO = 0.95


def casas_medidas(resumen: dict) -> list[dict]:
    """[{casa, con_cara, dentro_2cm}] de las casas con paso 3 medido (sin error y con alguna cara)."""
    filas = []
    for casa, d in resumen.items():
        p = d.get('paso3') if isinstance(d, dict) else None
        if not p or p.get('dentro_2cm') is None or not p.get('con_cara'):
            continue
        filas.append({'casa': casa, 'con_cara': p['con_cara'], 'dentro_2cm': p['dentro_2cm']})
    return filas


def porcentaje_global(filas: list[dict]) -> float | None:
    """Fracción dentro de 2 cm de todas las casas, ponderada por paredes con cara."""
    n = sum(f['con_cara'] for f in filas)
    return sum(f['dentro_2cm'] * f['con_cara'] for f in filas) / n if n else None


def sin_cara(resumen: dict) -> tuple[int, int]:
    """(paredes sin cara, paredes probadas) de las casas con paso 3; salta las que no traen `paredes_probadas`."""
    excluidas = probadas = 0
    for d in resumen.values():
        p = d.get('paso3') if isinstance(d, dict) else None
        if not p or p.get('paredes_probadas') is None:
            continue
        probadas += p['paredes_probadas']
        excluidas += max(p['paredes_probadas'] - (p.get('con_cara') or 0), 0)
    return excluidas, probadas


def motivo_mas_repetido(resumen: dict, carpeta: Path | None = None) -> str:
    if carpeta is not None:
        reparto = fallos_paso3.por_variante(resumen, carpeta).get('base', {})
        grupos = {k: v for k, v in reparto.items() if k != 'bien' and v}
        if grupos:
            g = max(grupos, key=grupos.get)
            return f'paredes con error «{g}» ({grupos[g]} de {sum(grupos.values())} que fallan, variante base)'
    errores = Counter(d['error'] for d in resumen.values() if isinstance(d, dict) and d.get('error'))
    if errores:
        e, n = errores.most_common(1)[0]
        return f'{e} ({n} casa(s))'
    return 'sin motivos de fallo registrados'


def ficha(resumen: dict, carpeta: Path | None = None) -> str:
    filas = casas_medidas(resumen)
    glob = porcentaje_global(filas)
    lineas = ['Revisión 10-02-2027: seguir, cambiar o cerrar (solo datos, sin decidir)']
    if glob is None:
        lineas.append('Paredes a 2 cm o menos: sin casas medidas')
    else:
        falta = OBJETIVO - glob
        lineas.append(f'Paredes a 2 cm o menos: {glob * 100:.1f} % frente al objetivo del {OBJETIVO * 100:.0f} %')
        lineas.append('Distancia al objetivo: ' + (f'faltan {falta * 100:.1f} puntos' if falta > 0
                                                    else f'superado por {-falta * 100:.1f} puntos'))
        orden = sorted(filas, key=lambda f: f['dentro_2cm'])
        peor, mejor = orden[0], orden[-1]
        lineas.append(f'Casa peor parada: {peor["casa"]} ({peor["dentro_2cm"] * 100:.0f} %)')
        lineas.append(f'Casa mejor parada: {mejor["casa"]} ({mejor["dentro_2cm"] * 100:.0f} %)')
        lineas.append(f'Casas medidas: {len(filas)} de {len(resumen)}')
        excluidas, probadas = sin_cara(resumen)
        if probadas:
            lineas.append(f'{excluidas} paredes sin cara excluidas de {probadas} probadas (no entran en el porcentaje)')
    lineas.append('Motivo de fallo más repetido: ' + motivo_mas_repetido(resumen, carpeta))
    return '\n'.join(lineas)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ruta = Path(sys.argv[1])
    print(ficha(json.loads(ruta.read_text(encoding='utf-8')), ruta.parent))
