# CEUTA v5 — corto documental en 2D (2:30)

Todo se dibuja en código. **Ninguna foto, ninguna maqueta 3D, ningún metraje de archivo.**
El método viene de [`lemomo-ai/lemo-opuscar`](https://github.com/lemomo-ai/lemo-opuscar):
un estilo es un sistema (retícula, una tipografía, un color señal, dos curvas de movimiento)
y las películas se renderizan fotograma a fotograma. Aquí el motor es Python + Pillow,
porque en esta máquina no hay navegador headless instalable.

## Entregado

| Archivo | Qué es |
|---|---|
| `out/ceuta-v5-web.mp4` | **el corto**: 1920×1080, 24 fps, 2:29.96, H.264 + AAC |
| `out/ceuta-v5.srt` | 34 entradas de subtítulos |
| `out/cartel-v5-16x9.jpg` | cartel horizontal |
| `out/cartel-v5-vertical.jpg` | cartel vertical 1080×1350 |

Carpeta en Drive: **CEUTA v5 - corto documental 2D (2:30)**
<https://drive.google.com/drive/folders/1x0YQyxmA5Xvz404g4kBO3gMzd63eEwpm>

## Cómo se hace

```
python3 audio.py           # voz + pulsos + foley → out/mix_raw.wav, out/cues.json
python3 render.py frames out/frames --workers 2   # 3.599 fotogramas, ~40 s
python3 subs.py            # .srt desde los tiempos de voz
python3 poster.py          # carteles
sh build.sh                # todo: audio → fotogramas → master → web → srt → cartel
```

`render.py` es reanudable (salta los fotogramas ya escritos) y paralelo.

## El sistema visual (fijo; no se cambia sin rehacerlo todo)

- **Retícula** de 12 columnas, márgenes 96 px, calles 24 px. Todo cae en la retícula;
  lo único que se sale —el tampón— es el elemento que señala lo no probado.
- **Una tipografía**: Archivo (OFL), cinco pesos. Sin segunda familia.
- **Un color señal**: `#C8342A`. Solo lo llevan la cifra protagonista, lo que está
  en duda y el tampón. Papel `#EAE9E5`, tinta `#111111`.
- **Dos curvas**: una de llegada (`ease_out`) para todo lo que aterriza; lineal solo
  para lo que se dibuja (líneas, subrayados).
- **Entradas por barrido**, nunca por fundido: el texto sale de una ventana, las
  barras crecen, las cuchillas cortan. El corte entre planos es un golpe seco.
- **Datos dibujados como formas**, no como gráficos de oficina: 80 puntos negros
  (1 punto = 1.000 personas) con 34 en rojo, una tira de calendario, una retícula de
  350 escaños, una resta de fueros.

## Reglas de contenido

- 11 datos, 11 fuentes: **cada plano lleva su fuente a pie de pantalla**.
- Ninguna persona dibujada: masas, puntos, papeles, puertas y mar.
- Lo no probado se cuenta entero y se marca: tampón `NO PROBADO` (la hipótesis
  israelí) y tampón `FALSO` (el bulo de la frontera abierta).
- El mapa de Ceuta está rotulado **«MAPA ESQUEMÁTICO: NO ES UN PLANO REAL»**.

## Limitaciones declaradas

- Duración 2:30, no los 8–10 minutos del documental largo: es el formato corto pedido.
  El guion largo sigue en `../v3/vo/` y su verificación en `../FACTS.md`.
- Voz: las 11 líneas están narradas; el cierre va rotulado, sin voz.
- No hay B-roll ni prensa: todo el peso lo llevan la tipografía, los datos y el montaje.
- Archivo se distribuye con licencia OFL; los `.otf` van en `fonts/`.
