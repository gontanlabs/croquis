# Especificación: el panel en la red del estudio, con llave

- **Fecha y commit de inicio:** 2026-12-31 · `568a7a2` (la revisión compara desde aquí: `git diff 568a7a2..HEAD`).
- **Aprobado por:** jefe del equipo, 2026-12-31, «lo que frena la prueba en VLANC sin pedir nada a Jose, primero; es
  pequeño y se deshace solo» (norma de Jose del 30-12 sobre las recomendadas). Leído: ficha, estante (Organizar el
  trabajo, Dar forma y apostar), aprendido; consulta: *Running Lean*, introducción («he prioritizes testing what's
  riskiest versus what's easiest»). La plantilla real, la otra candidata, no se puede probar: el portátil está apagado.

## Problema

Para probar Croquis en VLANC (fase 6), el iPad y los ordenadores del estudio tienen que llegar al panel por el wifi:
`python servidor.py --red`. Hoy eso abre el servidor a cualquiera de la red, sin nada que lo pare: puede ver las
viviendas, descargar sus planos, cambiar la configuración del estudio y subir ficheros. Y aun sin `--red`, una web
cualquiera abierta en el mismo ordenador puede mandar un `POST` a `http://localhost:8765/api/estudio` (el navegador lo
envía aunque no deje leer la respuesta) o leerlo todo con un nombre de dominio que apunte a `127.0.0.1`.

## Apetito

Una sesión corta. Sin cuentas ni usuarios: una sola llave por servidor.

## Solución

1. **La llave:** al arrancar con `--red`, el servidor lee `~/.croquis/llave.txt` (la crea la primera vez, aleatoria,
   fuera del repo) y escribe en la consola el enlace con llave (`http://<IP del equipo>:8765/panel?llave=…`) y, si
   está `qrcode`, su código QR en texto, para el iPad.
2. **Quién pasa:** lo que llega de este mismo equipo con la dirección `localhost` o `127.0.0.1`, siempre; lo demás,
   solo con la llave. El enlace con llave la guarda en una cookie (`HttpOnly`, `SameSite=Lax`, un año) y vuelve a la
   misma página sin la llave en la dirección. Sin llave, o con otra, una página en castellano que dice dónde está el
   enlace y deja escribirla.
3. **Siempre, con `--red` o sin él:** una petición que trae `Origin` de otra web se rechaza (403), y sin `--red` solo
   se atiende la dirección `localhost` o `127.0.0.1` (corta el truco del dominio que apunta a este equipo).
4. Cambiar la llave: borrar `llave.txt` y arrancar otra vez (los equipos que tenían la vieja tienen que abrir el
   enlace nuevo).

## Límites y lo que queda fuera

- Sin HTTPS: en el wifi la llave viaja sin cifrar. Vale para la red del estudio, no para internet; publicarlo fuera
  sigue siendo de Jose, en otra tarea.
- Sin cuentas ni permisos distintos por persona.
- La app de captura (`ipad.html`) y el panel no cambian: piden a la misma dirección, y la cookie va sola.

## Terminado cuando

- [x] `python scripts/comprobar.py` en verde y la CI en verde (`f8f2b1b`; la de los arreglos, al subirlos).
- [x] Test: con llave, sin ella se recibe 401 con la página; con una llave falsa, también; con la buena en la
      dirección, 302 a la misma página sin la llave y la cookie; con la cookie, 200.
- [x] Test: una petición con `Origin` de otra web da 403 y no cambia `estudio.json`; con `Host` de otro dominio sin
      `--red`, 403; los tests del panel de siempre siguen pasando.
- [x] Test: `llave.txt` se crea una vez y después se reutiliza.
- [x] Prueba real con el navegador: el panel en la IP del equipo, sin llave (página), con el enlace (entra) y usado. (Playwright por 192.168.0.34, 31-12).
