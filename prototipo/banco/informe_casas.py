"""Informe por casas del criterio del paso 3 (docs/DISENO.md): 2 cm o menos en el 95 % de las paredes."""

UMBRAL = 0.95


def evaluar_casas(resumenes):
    """Recibe resúmenes de paso3.resumen (opcionalmente con 'casa') y devuelve, de peor a mejor,
    una fila por casa con 'cumple'. Sin ninguna cara (dentro_2cm None) no cumple y va la primera."""
    filas = []
    for i, r in enumerate(resumenes):
        dentro = r.get('dentro_2cm')
        con_cara = r.get('con_cara') or 0
        filas.append({'casa': r.get('casa', f'casa {i + 1}'),
                      'paredes_probadas': r.get('paredes_probadas', 0), 'con_cara': con_cara,
                      'dentro_2cm': dentro, 'p90_mm': r.get('p90_mm'),
                      'cumple': bool(con_cara and dentro is not None and dentro >= UMBRAL)})
    return sorted(filas, key=lambda f: (-1.0 if f['dentro_2cm'] is None else f['dentro_2cm']))


def tabla_casas(resumenes):
    """Texto con la tabla del informe."""
    lineas = [f"{'casa':<12}{'probadas':>9}{'con cara':>9}{'≤2 cm':>8}{'p90 mm':>9}  cumple 95 %"]
    for f in evaluar_casas(resumenes):
        dentro = '—' if f['dentro_2cm'] is None else f"{f['dentro_2cm'] * 100:.0f} %"
        p90 = '—' if f['p90_mm'] is None else f"{f['p90_mm']:.1f}"
        lineas.append(f"{f['casa']:<12}{f['paredes_probadas']:>9}{f['con_cara']:>9}"
                      f"{dentro:>8}{p90:>9}  {'sí' if f['cumple'] else 'no'}")
    return '\n'.join(lineas)


def imprimir_casas(resumenes):
    print(tabla_casas(resumenes))
