# Ceuta: el expediente

Cortometraje de 77 s en español sobre la crisis de Ceuta de julio de 2026, el programa de PP y Vox
y la dimisión de Sánchez. Estilo `white-model` (maqueta blanca + datos proyectados como luz),
con un reparto de figuras de arcilla genéricas que actúan las tesis.

Hay dos versiones, mismo guion y mismo audio:

| Versión | Archivo | Qué cambia |
|---|---|---|
| **v2** (recomendada) | `out2/ceuta-el-expediente_v2_web.mp4` (15 MB) | añade personajes de arcilla |
| v1 | `out/ceuta-el-expediente.mp4` (se regenera con `build.sh`) | solo maqueta y datos |

| Archivo | Qué es |
|---|---|
| `poster.jpg` | fotograma de portada |
| `stills2/contact_v2.jpg` | hoja de contacto de la v2: los nueve bloques con sus personajes |
| `ceuta-el-expediente.srt` | subtítulos en español (9 líneas), válidos para las dos versiones |
| `ANALISIS.md` | el informe que sostiene el film: 6 hipótesis graduadas, intereses, aforamiento |
| `FACTS.md` | cada cifra con su fuente y su etiqueta hecho/interpretación/no probado |
| `TREATMENT.md` | estructuras candidatas, planos, reparto, reglas de honestidad |
| `CREDITS` | terceros, licencias y lo que el film no hace |
| `render2.py` · `build2.sh` | v2: motor con personajes y montaje |
| `render.py` · `audio.py` · `build.sh` | v1: motor sin personajes, sonido y montaje |

## El reparto (v2)

Todo el reparto es **genérico y ficticio**, definido por oficio y no por nacionalidad ni aspecto.
Ninguna persona real aparece dibujada; no se muestra a migrantes ni a víctimas.

| Figura | Bloques | Gesto |
|---|---|---|
| el censor | 02, 04 | un sobre que se convierte en marea (1 → 7) |
| el que nada | 03 | el espigón se estira; el que nada no llega |
| el titiritero | 04, 07 | hilos hay; titiritero, no consta |
| el policía | 05, 06 | lupa: 18 sombras, 0 firmas |
| el alcalde | 08 | prometer una valla y depender de la puerta del vecino |

## Reproducirlo

```sh
sh build.sh            # v1: ~25 min en 2 vCPU, 1.855 fotogramas a 1080p
sh build.sh --draft    # 640×360 a 12 fps, para revisar encuadres
sh build2.sh           # v2: fotogramas + un único encode 1080p + mux
sh build2.sh           # reanudable: salta los fotogramas que ya existen
```

Requiere `python3` con numpy y Pillow, y ffmpeg 7+ (o `pip install imageio-ffmpeg`).
Sin GPU: el 3D es voxel-splatting en numpy, no WebGL.

**Aviso de rendimiento:** en una máquina de 3 GB de RAM, re-encodear 1080p dos veces con
`-preset slow` acaba en `Killed`. Por eso `build2.sh` hace un solo pase de vídeo y muxea el audio
con `-c:v copy`.

## Por qué no usa el motor de la librería

El estilo `white-model` de Lemo-Opuscar dibuja con three.js en Chrome headless. Aquí no hay GPU
ni navegador, así que se reimplementa el mismo lenguaje visual (maqueta blanca, luz proyectada,
foco corto, grano en el master) en Python, con la misma gramática: una capa de datos por secuencia,
un gesto de luz por capa, y tres etiquetas de honestidad en pantalla.
