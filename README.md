# SHINOBI — La guerra de las cuatro invocaciones

Proyecto independiente para montar un reel cinematográfico de **30 segundos**, vertical **9:16 (1080×1920, 30 fps)**.

## Estado

- [x] Estructura del proyecto en GitHub.
- [x] Timeline de cuatro secuencias.
- [x] Guion de narración en español latino.
- [x] Pipeline FFmpeg con títulos/subtítulos, validación de fuentes y mezcla de audio flexible.
- [x] Validación automática de configuración y sintaxis en GitHub Actions.
- [x] Brief del plano de invocación japonesa preparado para Muse Video 2 ([ver brief](docs/muse-invocation-shot.md)).
- [ ] Clips cinematográficos finales.
- [ ] Voz final y música original/licenciada.
- [ ] Render de revisión y aprobación.

**Bloqueo actual:** Muse Video 2 no está disponible en el plan conectado. No se ha generado el plano ni se ha sustituido el motor. Los medios fuente tampoco están incorporados al repositorio.

El montaje no inventa clips ausentes: informa qué falta y se detiene. Los títulos y subtítulos del timeline se incrustan en cada escena. Voz y música se mezclan de forma independiente; una pista ausente no impide una revisión.

## Secuencias

1. **Aldea del Rayo** — apertura y atmósfera.
2. **Cuatro shinobi** — Naruto, Jiraiya, Sasuke y Raikage.
3. **Invocaciones** — criaturas fieles al universo Naruto y las tres invocaciones de sistemas operativos de las computadoras IA.
4. **Confrontación** — clímax y cierre.

## Medios requeridos

Coloca los clips en las rutas configuradas en `config/timeline.json`:

- `assets/scenes/01-aldea-del-rayo.mp4`
- `assets/scenes/02-cuatro-shinobi.mp4`
- `assets/scenes/03-invocaciones.mp4`
- `assets/scenes/04-confrontacion.mp4`

Audio:
- `assets/audio/narration.wav`
- `assets/audio/music.wav`

El guion está en `docs/narration-es.md`.

## Render

Requiere Python 3.10+ y FFmpeg/ffprobe instalados.

```bash
python scripts/render.py
```

Para una previsualización muda (solo si ya existen los clips):

```bash
python scripts/render.py --allow-missing-audio --output renders/silent-review.mp4
```

Salida: `renders/shinobi-review.mp4`. Los medios generados no se versionan en Git.
