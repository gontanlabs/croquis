# La visita de prueba en VLANC (fase 6)

Cómo se usa Croquis en una visita de verdad con lo que ya hay: escaneo con el iPad, medidas con el láser tecleadas en
el iPad y láminas en la plantilla del estudio. Ensayado de punta a punta el 1-1-2027 con la casa del 21-11 y la
plantilla real (`docs/BITACORA.md`): 7 estancias, 37 preguntas, 8 láminas en PDF en menos de un minuto y medio.

## Qué hace falta

- **iPad Pro o iPhone Pro** (con LiDAR) con **OpenPlan3D Capture** (gratis, App Store) y la app de **Tailscale**
  con la cuenta de Jose. El iPad tiene que tener internet en la visita (wifi del cliente, datos o el móvil
  compartiendo conexión).
- **El láser** (Bosch GLM 40-31) y una **cinta** para los grosores de tabique y fachada.
- **El sobremesa encendido**, con Croquis en marcha en la red (`python prototipo/servidor.py --red`). Lo arranca el
  chat de Croquis, en segundo plano. El iPad llega a él por Tailscale (`100.70.180.86`); en la red de Tailscale el
  tráfico va cifrado aunque Croquis sea `http`.
- **La plantilla del estudio** cargada en el panel (`/panel`), con el número de lámina elegido en «Cajetín: número de
  lámina» (en la plantilla de VLANC, `NUM`). Así las copias de alzados y secciones salen EA.03.1, EA.03.2…

## La víspera (lo hace el chat de Croquis)

1. Abrir el puerto 8765 solo en Tailscale, una vez: `New-NetFirewallRule -DisplayName "Croquis (Tailscale)"
   -Direction Inbound -Protocol TCP -LocalPort 8765 -InterfaceAlias Tailscale -Action Allow` (hoy no hay ninguna regla
   que lo deje pasar).
2. Arrancar el servidor con `--red` y pasar a Jose el enlace con llave (`http://100.70.180.86:8765/i?llave=…`) y su
   QR, para abrirlo una vez en Safari del iPad: la llave se queda guardada un año.
3. Comprobar desde el iPad, antes de salir, que la página abre.

## En la vivienda

1. **Escanear** con OpenPlan3D Capture, estancia a estancia y sin prisa, mirando techo y suelo.
2. **Exportar** la captura completa: Compartir › «Guardar en Archivos».
3. En Safari, la página de Croquis (`/i`): el nombre de la vivienda, el zip y «Subir el escaneo» (el zip puede pesar
   cientos de MB: mejor con wifi).
4. **Contestar lo que pide**, con el plano a la vista y la pared marcada:
   - si una pared sale torcida, cómo es (en diagonal, recta o no hay pared);
   - en cada estancia, sus dos luces de pared a pared y la altura libre, con el láser apoyado en una pared por donde
     no haya muebles;
   - si tiene huecos, pilares o vigas;
   - en cada puerta, el grosor del tabique, y una vez el de la fachada en una ventana, con cinta.
5. «Sacar los planos». Si alguna medida no cuadra, la página dice cuál volver a medir: se mide otra vez antes de irse.

## En el estudio

1. En el panel (`/panel`), la vivienda: rellenar promotor, referencia y dirección del cajetín y sacar los planos otra
   vez.
2. Descargar el zip con el DXF y los PDF. Las cotas que no cumplen ±5 mm llevan «≈».
3. Lo que haya que mirar a mano, apuntarlo para el informe de la prueba: cuánto se tardó, qué preguntas sobraron y qué
   cotas salieron con «≈».

## Lo que todavía no hace

- Las paredes en diagonal de verdad y lo que el escáner no ve (huecos, pilares, vigas) salen del escaneo y con «≈».
- Sin el iPad conectado no hay preguntas: el escaneo se puede subir después, pero las medidas se tienen que tomar en
  la vivienda.
