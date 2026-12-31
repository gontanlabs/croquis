"""Panel web del estudio: su plantilla y sus plumillas, la revisión de los nombres de `estudio.json` contra la
plantilla, y las viviendas escaneadas con el iPad con sus planos (spec: `docs/specs/panel-web.md`).

La carpeta del estudio es la de `estudio.CONFIG` (`~/.croquis/`): ahí van `plantilla.dxf`, `plumillas.ctb` y
`estudio.json`, fuera del repo. Lo que se sustituye se guarda antes como `<fichero>.anterior`. Las funciones reciben la
ruta de `estudio.json` para poder probarlas en una carpeta temporal.
"""
from __future__ import annotations

import datetime
import io
import json
import os
import shutil
import threading
import time
import zipfile
from pathlib import Path


import estudio
import ipad

EJEMPLO = Path(__file__).resolve().parent / 'estudio.ejemplo.json'
TOPE = 100 << 20                       # 100 MB: la subida más grande que se acepta (plantilla o plumillas)

# Cada nombre de `estudio.json` que tiene que existir en la plantilla: (clave, tipo, qué es, en castellano)
CAMPOS = [
    ('capas.muro', 'capa', 'Muros'), ('capas.tabique', 'capa', 'Tabiques'), ('capas.relleno', 'capa', 'Relleno de lo cortado'),
    ('capas.cotas', 'capa', 'Cotas'), ('capas.textos', 'capa', 'Textos'), ('capas.puertas', 'capa', 'Puertas'),
    ('capas.ventanas', 'capa', 'Ventanas'), ('cuadro.capa', 'capa', 'Cuadro de superficies'),
    ('capas_alzado.cortado', 'capa', 'Alzado: lo cortado'), ('capas_alzado.lejos', 'capa', 'Alzado: lo que se ve'),
    ('capas_alzado.huecos', 'capa', 'Alzado: huecos'),
    ('estilo_cota', 'estilo_cota', 'Estilo de cota'), ('estilo_texto', 'estilo_texto', 'Estilo de texto'),
    ('laminas.distribucion', 'presentacion', 'Lámina de distribución'), ('laminas.cotas', 'presentacion', 'Lámina de cotas'),
    ('laminas.alzado', 'presentacion', 'Lámina de alzados'), ('laminas.seccion', 'presentacion', 'Lámina de secciones'),
    ('cajetin.bloque', 'bloque', 'Bloque del cajetín'),
    ('cajetin.campos.fecha', 'atributo', 'Cajetín: fecha'), ('cajetin.campos.promotor', 'atributo', 'Cajetín: promotor'),
    ('cajetin.campos.direccion', 'atributo', 'Cajetín: dirección'),
    ('cajetin.campos.referencia', 'atributo', 'Cajetín: referencia'),
    ('cajetin.campos.subtitulo', 'atributo', 'Cajetín: subtítulo'),
    ('cajetin.campos.numero', 'atributo', 'Cajetín: número de lámina (si hay varias de alzados o secciones)'),
]
OPCIONALES = {'cajetin.campos.numero'}      # sin elegir no es una falta
NUMEROS = [('grosor_muro_desde', 'Muro desde (m de grosor; lo más fino es tabique)'),
           ('separacion_cota', 'Separación de la cota a la pared (m)'), ('altura_texto', 'Altura del texto (m)')]
TIPOS = {'capa': 'La capa', 'estilo_cota': 'El estilo de cota', 'estilo_texto': 'El estilo de texto',
         'presentacion': 'La presentación', 'bloque': 'El bloque', 'atributo': 'El atributo'}


# El servidor atiende cada petición en su hilo: leer y reescribir `estudio.json` va de uno en uno (en Windows, sustituir
# un fichero que otro hilo tiene abierto da «Acceso denegado»)
_CERROJO = threading.RLock()


class ErrorPanel(ValueError):
    """Un error que se enseña tal cual en el panel (en castellano)."""


def _config(ruta: Path | None) -> Path:
    return Path(ruta) if ruta else estudio.CONFIG


def _leer(ruta: Path) -> dict:
    """`estudio.json` tal cual (sin expandir `~`); si no hay, el ejemplo sin su nota."""
    f = ruta if ruta.exists() else EJEMPLO
    with _CERROJO:
        conf = json.loads(f.read_text(encoding='utf-8'))
    conf.pop('_nota', None)
    return conf


def _get(conf: dict, clave: str):
    v = conf
    for k in clave.split('.'):
        if not isinstance(v, dict) or k not in v:
            return None
        v = v[k]
    return v


def _set(conf: dict, clave: str, valor) -> None:
    *ruta, ultima = clave.split('.')
    v = conf
    for k in ruta:
        v = v.setdefault(k, {})
    v[ultima] = valor


def _escribir(ruta: Path, conf: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if ruta.exists():
        shutil.copy2(ruta, ruta.with_name(ruta.name + '.anterior'))
    tmp = ruta.with_name(ruta.name + '.tmp')
    tmp.write_text(json.dumps(conf, ensure_ascii=False, indent=2), encoding='utf-8')
    _reemplazar(tmp, ruta)


def _reemplazar(origen: Path, destino: Path) -> None:
    """`os.replace`, con unos reintentos: en Windows falla si otro programa tiene el destino abierto un momento."""
    for intento in range(20):
        try:
            return os.replace(origen, destino)
        except PermissionError:
            if intento == 19:
                raise
            time.sleep(0.1)


def inventario(dxf) -> dict:
    """Lo que tiene la plantilla: capas, estilos, presentaciones y bloques con sus atributos."""
    doc = estudio.abrir_dxf(dxf)
    bloques = {}
    for b in doc.blocks:
        if b.name.startswith('*') or b.is_any_layout:
            continue
        etiquetas = [a.dxf.tag for a in b.query('ATTDEF')]
        if etiquetas:
            bloques[b.name] = etiquetas
    return {
        'capa': sorted(l.dxf.name for l in doc.layers),
        'estilo_cota': sorted(d.dxf.name for d in doc.dimstyles),
        'estilo_texto': sorted(s.dxf.name for s in doc.styles if s.dxf.name),
        'presentacion': [n for n in doc.layouts.names_in_taborder() if n.lower() != 'model'],
        'bloque': sorted(bloques),
        'atributos': bloques,
    }


def revisar(conf: dict, inv: dict) -> list[dict]:
    """Los nombres de la configuración que no están en la plantilla, con su texto para el panel."""
    faltas = []
    bloque = _get(conf, 'cajetin.bloque')
    for clave, tipo, que in CAMPOS:
        valor = _get(conf, clave)
        opciones = inv['atributos'].get(bloque, []) if tipo == 'atributo' else inv[tipo]
        if valor in opciones or (not valor and clave in OPCIONALES):
            continue
        donde = f'en el bloque «{bloque}»' if tipo == 'atributo' else 'en la plantilla'
        texto = (f'{que}: sin elegir' if not valor else f'{TIPOS[tipo]} «{valor}» no está {donde}')
        faltas.append({'campo': clave, 'valor': valor, 'tipo': tipo, 'texto': texto})
    return faltas


def estado(config: Path | None = None) -> dict:
    """Todo lo que enseña la página del estudio."""
    ruta = _config(config)
    conf = _leer(ruta)
    plantilla = Path(os.path.expanduser(conf.get('plantilla', '')))
    plumillas = Path(os.path.expanduser(conf.get('plumillas') or '')) if conf.get('plumillas') else None
    hay_plantilla = bool(conf.get('plantilla')) and plantilla.is_file() and ruta.exists()
    inv, error = None, None
    if hay_plantilla:
        try:
            inv = inventario(plantilla)
        except Exception as e:                       # la plantilla guardada ya no se abre
            error = f'La plantilla guardada no se abre: {type(e).__name__}: {e}'
    bloque = _get(conf, 'cajetin.bloque')
    campos = []
    for clave, tipo, que in CAMPOS:
        opciones = (inv['atributos'].get(bloque, []) if tipo == 'atributo' else inv[tipo]) if inv else []
        campos.append({'campo': clave, 'tipo': tipo, 'que': que, 'valor': _get(conf, clave), 'opciones': opciones,
                       'opcional': clave in OPCIONALES})
    return {
        'configurado': ruta.exists(),
        'plantilla': plantilla.name if hay_plantilla else None,
        'plumillas': plumillas.name if plumillas and plumillas.is_file() else None,
        'error': error,
        'campos': campos,
        'numeros': [{'campo': c, 'que': q, 'valor': _get(conf, c)} for c, q in NUMEROS],
        'faltas': revisar(conf, inv) if inv else [],
        'listo': bool(inv) and not revisar(conf, inv),
    }


def _sustituir(tmp: Path, destino: Path) -> None:
    if destino.exists():
        shutil.copy2(destino, destino.with_name(destino.name + '.anterior'))
    try:
        _reemplazar(tmp, destino)
    except PermissionError:
        raise ErrorPanel(f'«{destino.name}» está abierto en otro programa: ciérralo y súbelo otra vez. '
                         'Se queda el anterior.') from None


def subir_plantilla(tmp: Path, config: Path | None = None) -> dict:
    """Comprueba que `tmp` es un DXF que se abre y lo deja como plantilla del estudio. Si no vale, no toca nada."""
    ruta = _config(config)
    tmp = Path(tmp)
    try:
        cabeza = tmp.read_bytes()[:6]
        if cabeza.startswith(b'AC10'):
            raise ErrorPanel('Es un DWG. Guárdalo como DXF en AutoCAD (Guardar como › Tipo: DXF) y súbelo otra vez.')
        try:
            inventario(tmp)
        except Exception as e:
            raise ErrorPanel(f'La plantilla no se puede abrir como DXF ({type(e).__name__}). ¿Es la plantilla, '
                             'guardada como DXF?') from e
        destino = ruta.parent / 'plantilla.dxf'
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with _CERROJO:
            _sustituir(tmp, destino)
            conf = _leer(ruta)
            conf['plantilla'] = str(destino)
            _escribir(ruta, conf)
    finally:
        tmp.unlink(missing_ok=True)
    return estado(ruta)


def subir_plumillas(tmp: Path, config: Path | None = None) -> dict:
    """Comprueba que `tmp` es una tabla de plumillas `.ctb` que se lee y la deja como la del estudio."""
    import imprimir
    ruta = _config(config)
    tmp = Path(tmp)
    try:
        try:
            imprimir.leer_ctb(tmp)
        except Exception as e:
            raise ErrorPanel(f'No es una tabla de plumillas .ctb de AutoCAD que se pueda leer ({type(e).__name__}).') from e
        destino = ruta.parent / 'plumillas.ctb'
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with _CERROJO:
            _sustituir(tmp, destino)
            conf = _leer(ruta)
            conf['plumillas'] = str(destino)
            _escribir(ruta, conf)
    finally:
        tmp.unlink(missing_ok=True)
    return estado(ruta)


def guardar(cambios: dict, config: Path | None = None) -> dict:
    """Cambia nombres y números de `estudio.json` (solo los de `CAMPOS` y `NUMEROS`)."""
    with _CERROJO:
        return _guardar(cambios, _config(config))


def _guardar(cambios: dict, ruta: Path) -> dict:
    conf = _leer(ruta)
    validos = {c for c, _, _ in CAMPOS}
    for clave, valor in cambios.items():
        if clave in validos:
            if not isinstance(valor, str):
                raise ErrorPanel(f'{clave}: tiene que ser un nombre')
            _set(conf, clave, valor)
        elif clave in dict(NUMEROS):
            try:
                n = float(str(valor).replace(',', '.'))
            except ValueError:
                raise ErrorPanel(f'{dict(NUMEROS)[clave]}: «{valor}» no es un número') from None
            if not 0 < n < 10:
                raise ErrorPanel(f'{dict(NUMEROS)[clave]}: {n} no es razonable (entre 0 y 10 m)')
            _set(conf, clave, n)
        else:
            raise ErrorPanel(f'{clave}: no es un campo del estudio')
    _escribir(ruta, conf)
    return estado(ruta)


# ---------------------------------------------------------------- viviendas

def _ficheros(c: Path, datos: Path) -> dict:
    base = c.relative_to(datos.resolve()).as_posix()
    dxf = c / 'estado-actual.dxf'
    pdfs = sorted(c.glob('estado-actual*.pdf'))
    return {
        'dxf': f'/planos/{base}/{dxf.name}' if dxf.exists() else None,
        'pdfs': [{'nombre': p.name, 'url': f'/planos/{base}/{p.name}'} for p in pdfs],
        'fecha_planos': (datetime.datetime.fromtimestamp(dxf.stat().st_mtime).strftime('%d/%m/%Y %H:%M')
                         if dxf.exists() else None),
    }


def _fecha(c: Path) -> str:
    try:
        return datetime.datetime.strptime(c.name, '%Y%m%d-%H%M%S').strftime('%d/%m/%Y %H:%M')
    except ValueError:
        return datetime.datetime.fromtimestamp((c / 'estado.json').stat().st_mtime).strftime('%d/%m/%Y %H:%M')


def viviendas(datos: Path) -> list[dict]:
    """Los escaneos del iPad (`<vivienda>/ipad/<id>/estado.json`), del más nuevo al más viejo."""
    datos = Path(datos).resolve()
    lista = []
    for f in datos.glob('*/ipad/*/estado.json'):
        c = f.parent
        ident = c.relative_to(datos).as_posix()
        fila = {'id': ident, 'fecha': _fecha(c), 'orden': f.stat().st_mtime, **_ficheros(c, datos)}
        try:
            v = ipad.vista(datos, ident)
            fila.update(nombre=v['nombre'], hechas=v['hechas'], total=v['total'])
        except Exception as e:                       # un escaneo roto (o a medio escribir) no tumba la lista
            try:
                nombre = json.loads(f.read_text(encoding='utf-8')).get('nombre', ident)
            except Exception:
                nombre = ident
            fila.update(nombre=nombre, error=f'{type(e).__name__}: {e}')
        lista.append(fila)
    return sorted(lista, key=lambda x: -x['orden'])


def vivienda(datos: Path, ident: str) -> dict:
    """Un escaneo: su planta y medidas (`ipad.vista`), las medidas sospechosas y sus planos."""
    datos = Path(datos).resolve()
    v = ipad.vista(datos, ident)
    c = ipad._carpeta(datos, ident)
    est = ipad._estado(c)
    return {**v, 'fecha': _fecha(c), 'sospechosas': est.get('sospechosas', []), 'cajetin': ipad.cajetin(est),
            **_ficheros(c, datos)}


def _escaneo(datos: Path, ident: str) -> Path:
    """La carpeta de un escaneo de dentro de `datos`, o un error del panel si no existe."""
    if not isinstance(ident, str):
        raise ErrorPanel('El escaneo se pide por su nombre.')
    try:
        c = ipad._carpeta(datos, ident)
    except ValueError:
        c = None
    if not ident or c is None or not (c / 'estado.json').is_file():
        raise ErrorPanel(f'No hay ningún escaneo «{ident}».')
    return c


def guardar_cajetin(datos: Path, ident: str, cambios: dict) -> dict:
    """Promotor, referencia y dirección del cajetín de un escaneo, en su `estado.json` (salen en los planos)."""
    datos = Path(datos).resolve()
    c = _escaneo(datos, ident)
    if not isinstance(cambios or {}, dict):
        raise ErrorPanel('El cajetín tiene que llegar como campos con su texto.')
    limpio = {}
    for clave, valor in (cambios or {}).items():
        if clave not in ipad.CAJETIN:
            raise ErrorPanel(f'{clave}: no es un campo del cajetín')
        if not isinstance(valor, str):
            raise ErrorPanel(f'{clave}: tiene que ser un texto')
        valor = ' '.join(''.join(ch if ch.isprintable() else ' ' for ch in valor).split())   # sin controles
        if len(valor) > 200:
            raise ErrorPanel(f'{clave}: demasiado largo para el cajetín (más de 200 letras)')
        limpio[clave] = valor
    with ipad.CERROJO:
        est = ipad._estado(c)
        est['cajetin'] = {**ipad.cajetin(est), **limpio}
        ipad._guardar_estado(c, est)
    return vivienda(datos, ident)


def sacar_planos(datos: Path, ident: str, config: Path | None = None, cajetin: dict | None = None) -> dict:
    """`ipad.planos` con la configuración del estudio, solo si está completa (si no, dice qué falta). `cajetin`: lo
    que el estudio ha escrito en el cajetín, que se guarda antes."""
    ruta = _config(config)
    e = estado(ruta)
    if not e['plantilla']:
        raise ErrorPanel('Falta la plantilla del estudio: súbela en «Estudio».')
    if e['error']:
        raise ErrorPanel(e['error'])
    if e['faltas']:
        raise ErrorPanel('La configuración del estudio no cuadra con la plantilla: '
                         + '; '.join(f['texto'] for f in e['faltas']) + '. Corrígelo en «Estudio».')
    _escaneo(Path(datos).resolve(), ident)
    if cajetin:
        guardar_cajetin(datos, ident, cajetin)
    with _CERROJO:
        conf = estudio.leer_config(ruta)
    r = ipad.planos(Path(datos), ident, conf=conf)
    return {**r, 'vivienda': vivienda(datos, ident)}


def zip_vivienda(datos: Path, ident: str) -> tuple[str, bytes]:
    """El DXF y los PDF de un escaneo, en un zip en memoria: (nombre del zip, bytes)."""
    datos = Path(datos).resolve()
    c = ipad._carpeta(datos, ident)
    ficheros = [c / 'estado-actual.dxf', *sorted(c.glob('estado-actual*.pdf'))]
    ficheros = [f for f in ficheros if f.exists()]
    if not ficheros:
        raise ErrorPanel('Esta vivienda aún no tiene planos: sácalos primero.')
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in ficheros:
            z.write(f, f.name)
    nombre = ipad._slug(ipad._estado(c).get('nombre', 'vivienda'))
    return f'{nombre}-{c.name}.zip', b.getvalue()
