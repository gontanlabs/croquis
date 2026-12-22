# Conexiones

Qué ofrece Croquis a los demás proyectos y qué usa de ellos (L-060). Si cambias algo de «Ofrece» que otros usan, avísales: `python C:/Users/jgont/lab/herramientas/organizacion/tablon.py publicar --tema <tema> "qué cambia" --revisar "qué mirar"` (con `--rompe` si deja de funcionar algo, y antes del commit). Los avisos de lo que usas te llegan solos. Formato de cada línea: `- tema: qué es · rutas: patrones`. Los temas que ya existen: `tablon.py mapa`.

## Ofrece

Nada a otros chats: Croquis es una herramienta para VLANC y nadie del laboratorio usa su código. La copia de seguridad de la raíz copia `levantamientos/` (fuera de git y de Syncthing): si esa carpeta cambia de sitio, se avisa a la raíz por el buzón.

## Usa

- plantilla: la plantilla de proyectos (de ella salen `scripts/comprobar.py`, la CI y los documentos)
- ganchos-claude: los ganchos comunes de Claude Code (arranque, cierre continuo, seguir trabajando)
- buzon-y-tablon: el buzón entre sesiones y el tablón de avisos
- horas: el contador de horas (sus horas cuentan para VLANC, «Herramientas internas · Desarrollo»)
- biblioteca-libros: los libros descompuestos y su buscador (citas, tensiones)
- equipo-especialistas: el skill equipo y sus papeles (ingeniería, cliente, arte…)
