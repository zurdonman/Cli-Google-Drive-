# Ceuta: el expediente

Documental de **9:23** en español, en **10 capítulos**, sobre la crisis de Ceuta del 30 y 31 de julio
de 2026: la sentencia del Supremo, las entradas a nado, las tres cifras oficiales, el programa de PP y
Vox, **la teoría conspirativa contada entera** y desmontada después, y las elecciones del 29N con los
resultados completos.

| Versión | Archivo | Duración |
|---|---|---|
| **v3** (recomendada) | `v3/ceuta-v3-web.mp4` (34 MB) · master `v3/ceuta-v3-master.mp4` | 9:23, 1280×720, 10 capítulos |
| v2 (obsoleta) | `out2/ceuta-el-expediente_v2_web.mp4` | 1:17 |
| v1 (obsoleta) | `out/ceuta-el-expediente.mp4` | 1:17 |

## Los 10 capítulos

| # | Capítulo | Qué contiene |
|---|---|---|
| 01 | LA GEOGRAFÍA | 20 km², 83.595 habitantes, el Tarajal, el Hacho, el puerto |
| 02 | LA SENTENCIA | STS 814/2026, el «elemento de contención» y el aviso de la Guardia Civil |
| 03 | EL DÍA | 70.000–80.000 personas en 48 h · 37.500 retornos · 34 cuerpos · 88 muertes · tres versiones de la autoría |
| 04 | EL PROGRAMA | lo que PP y Vox prometieron antes de los informes, con cronología y el hueco del artículo 6 |
| 05 | LA TEORÍA | la tesis de la coerción israelí-marroquí, contada entera en cuatro pasos, etiquetada NO PROBADO |
| 06 | LOS INDICIOS | embajadas del 16-17 sep, Barak MX 430 M€, Ofek 13, la tesis china: qué hay y qué falta |
| 07 | LA PRUEBA | seis hipótesis graduadas (H1–H6) y la síntesis: hecho ≠ a quién le sirvió |
| 08 | LAS URNAS | 29N: 79,52 %, PP 132, PSOE 116, Vox 52, SALF 462.618 votos y 0 escaños |
| 09 | LOS NÚMEROS | variación de escaños, quién sube y quién se hunde, 14 de 48 candidaturas |
| 10 | EL DESPUÉS | dimisión del 30N, el aforamiento (arts. 71 y 102 CE), lo que sí encaja y lo que sigue abierto |
| — | CIERRE | instrucciones de lectura + **llamada al espectador en pantalla y en la voz**: ¿parte 2?, ¿en qué me equivoco?, ¿qué falta? — «déjalo en los comentarios» |

## En Google Drive

| Archivo | ID |
|---|---|
| `CEUTA - el expediente (v3, 9 min, 10 capítulos).mp4` (raíz de Mi unidad, público) | `1BwTUxyiQlNjcxke08j4OAeV8ZbZt1gbk` |
| `CEUTA v3 - cartel.jpg` (público) | `1uLPC-ZV_r4qpSTWCjl3d3gEXTo4Y7mZG` |
| `CEUTA v3 - subtitulos.srt` (público) | `1pJBgygXwnRUP157uZR3OI3ghzhH6n9Lv` |

## Archivos

| Archivo | Qué es |
|---|---|
| `v3/poster3.jpg` | cartel |
| `v3/contacto3.jpg` | hoja de contactos del render real (22 fotogramas) |
| `v3/ceuta-v3.srt` | subtítulos en español, 97 entradas |
| `FACTS.md` | cada cifra con fuente y etiqueta hecho/interpretación/no probado |
| `ANALISIS.md` | el informe que sostiene el film: 6 hipótesis graduadas, intereses, aforamiento |
| `TREATMENT.md` | estructuras, planos, reparto y reglas de honestidad |
| `CREDITS` | terceros, licencias y lo que el film no hace |
| `engine.py` | motor: maqueta de Ceuta (voxel splatting en numpy), arcilla, tipografía, gráficos |
| `render3.py` | v3: guion por capítulos, planos, capas de datos, subtítulos quemados |
| `audio3.py` | v3: colchón armónico por capítulo, pulso, foley de corte y mezcla con la narración |
| `render_frames.py` | render en paralelo de los fotogramas |
| `subs3.py` · `poster3.py` | subtítulos `.srt` y cartel/hoja de contactos |
| `build3.sh` | v3: audio → fotogramas → **un único encode** → versión ligera |

## El reparto (v3)

Todo el reparto es **genérico y ficticio**, definido por oficio. Ninguna persona real aparece
dibujada; no se muestra a migrantes ni a víctimas.

| Figura | Capítulos | Lo que dice su rótulo |
|---|---|---|
| la portavoz | 01, 04, 09 | «20 km²: todo cabe en un plano» · «462.618 votos, cero escaños» |
| la jueza | 02, 10 | «un fallo del Supremo, un sobre, una marea» |
| el que nada | 03 | «el que nada no llega» |
| el censor | 05 | «el bulo: un sobre que se convierte en marea» |
| el policía | 06 | «430 millones y ni un papel firmado» |
| el titiritero | 07 | «hilos hay; titiritero, no consta» |
| el alcalde | 08 | «las urnas no leen informes» |

## Reproducirlo

```sh
pip install --break-system-packages numpy pillow imageio-ffmpeg
sh build3.sh            # v3 completo: audio, 13.475 fotogramas, encode y versión ligera
sh build3.sh            # reanudable: salta los fotogramas que ya existen
```

Sin GPU: el 3D es voxel-splatting en numpy, no WebGL. La maqueta se recalcula sólo cuando la cámara
cambia lo suficiente (cuantización), y los fotogramas se reparten entre los núcleos disponibles.

**Aviso de rendimiento:** en una máquina de 3 GB de RAM, re-encodear 1080p dos veces acaba en
`Killed`. Por eso `build3.sh` hace un solo pase de vídeo (720p, CRF 19) y la versión ligera se
deriva de ese master.
