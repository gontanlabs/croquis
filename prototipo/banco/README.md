# Banco de pruebas con ARKitScenes

## Para qué sirve

Mide, con datos reales de Apple (ARKitScenes: escaneos de iPad Pro con LiDAR y, de referencia, el láser Faro), tres cosas
que la app necesitará saber:

1. **Error del sensor** del iPad frente al láser, por tramos de distancia (sesgo y p90).
2. **Dónde pone el iPad la cara de cada pared** respecto al láser (error en mm).
3. **Prueba del paso 3** (cara real de cada pared): se estropean las paredes de la referencia como lo haría RoomPlan
   (desplazadas hasta ±15 cm, giradas hasta ±3°) y se comprueba que `detectar.caras_de_pared` las devuelve a su sitio.

Licencia de los datos: Apple, no comercial (ver `docs/DISENO.md`). Los datos no van al repo.

## Qué hace cada script

Todos se lanzan desde `prototipo/` (`python banco/<script>.py ...`). Un «escaneo» es la carpeta
`levantamientos/arkitscenes/<video_id>/`.

| Script | Qué hace |
|---|---|
| `descargar.py` | Baja de Apple solo lo que usa el banco (profundidad del iPad, confianza, trayectoria, intrínsecos, profundidad del láser proyectada), ~450 MB por escaneo. `python banco/descargar.py 8` elige 8 escaneos más, cada uno de una casa distinta y con láser Faro (del fold Validation); `python banco/descargar.py 42444966` baja ese. Lo ya descargado se salta. |
| `arkit.py` | Biblioteca y script. Construye las nubes del iPad y del láser proyectado (en `nubes.npz`, tarda unos minutos la primera vez), saca las paredes de referencia y mide el error del sensor y de las caras. Como script, `python banco/arkit.py <escaneo>` escribe `banco.json`. |
| `faro.py` | Referencia completa: lee por rangos HTTP una muestra (~5 %) de la nube Faro de la visita (~2 GB cada una) y la encaja en el sistema del iPad (correlación en planta, altura por histograma, ICP). `python banco/faro.py <escaneo>` escribe `faro.npy` e imprime el informe del encaje. **Descarga datos de red.** |
| `paso3.py` | Prueba del paso 3 sobre un escaneo. Usa `faro.npy` si existe; si no, el láser proyectado. Escribe `paso3.json` e imprime el resumen (error mediano, p90, máx, % dentro de 2 cm). |
| `ver.py` | Solo biblioteca de dibujos de control: `planta(nubes, salida)` pinta nubes superpuestas vistas desde arriba en un PNG. No se lanza solo. |
| `todo.py` | Orquesta lo anterior para todas las casas descargadas y deja el resumen en `levantamientos/arkitscenes/resumen.json`. |

## Orden de lanzamiento

0. Tener en `levantamientos/arkitscenes/` los ficheros `metadata.csv` y `mapping.csv` de ARKitScenes (los scripts no
   los bajan). `descargar.py` solo lee `metadata.csv` en modo `<n>` (para elegir escaneos); con un `video_id`
   concreto no lo necesita. `faro.py` sí lee los dos.
1. `python banco/descargar.py <n>` (o un `video_id`).
2. `python banco/todo.py`: por cada casa pasa `arkit` (nubes y error del sensor), `faro` (si no hay `faro.npy`) y
   `paso3`. Es lo normal.

Para ir a mano, escaneo a escaneo: `arkit.py` → `faro.py` → `paso3.py`. Se pasa la carpeta del escaneo; la ruta
desde `prototipo/` es `../levantamientos/arkitscenes/<video_id>` (los scripts guardan los datos en la raíz del repo,
`parents[2]` de `banco/`). Por ejemplo:

    python banco/arkit.py ../levantamientos/arkitscenes/42444966

## Dónde quedan los datos

Todo bajo `levantamientos/arkitscenes/` (raíz del repo):

- `<video_id>/`: lo descargado, más `nubes.npz` (nubes iPad y láser), `faro.npy` (Faro encajado), `banco.json` (si se
  lanzó `arkit.py`) y `paso3.json`.
- `faro/<visita>/<id>.npy`: muestras de las nubes Faro ya leídas (caché compartida por visita).
- `resumen.json`: resumen de `todo.py`, una entrada por casa (`sensor`, `encaje`, `paso3` con `sesgo_mm`, o `error`).

## Cómo reanudar la casa que falta

Todo es incremental, así que basta con volver a lanzar:

- `descargar.py` salta los ficheros ya bajados; si se cortó, se relanza con el mismo `video_id`. Los restos
  `*.tmp` solo se sobrescriben solos si el corte fue **durante la descarga**. Si el corte llegó **al descomprimir un
  zip**, la carpeta (`confidence/`, `lowres_depth/`, etc.) queda a medias y, al existir, se salta al relanzar: hay que
  **borrar esa carpeta** y relanzar.
- Los ficheros guardados al final de un paso (`faro/<visita>/<id>.npy`, `nubes.npz`) pueden quedar **corruptos** si el
  corte llega justo al guardarlos (se dan por buenos solo con existir). En ese caso, bórrense para que se rehagan.
- `python banco/todo.py` salta las casas que ya están en `resumen.json`, así que solo procesa las que faltan. Una casa
  que falla se apunta con su `error` y no para las demás; para repetirla, bórrese su entrada de `resumen.json` o
  lánzese con `--de-nuevo` (repite **todas**).
- Dentro de una casa se reaprovecha lo hecho: `nubes.npz`, `faro.npy` y las muestras de `faro/` no se recalculan si
  existen. Para rehacer un paso, bórrese ese fichero.
