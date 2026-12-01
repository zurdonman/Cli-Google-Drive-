# Lemo-Opuscar: análisis de la herramienta y de su skill

> Repo analizado: <https://github.com/lemomo-ai/lemo-opuscar> · versión **2.0.0** · rama `main`, último commit `439b98a` (26-nov-2026, 151 commits).
> Análisis hecho el 2026-12-01 sobre un clon disperso (`--depth 1 --filter=blob:none --sparse`), leyendo `AGENTS.md`, `DIRECTOR.md`, `TECHNIQUE.md`, `core/README.md`, `plugin/skills/lemo-opuscar/SKILL.md`, `LICENSE` y `styles/ink-wash/*`.
> Conclusión en una línea: **es un estudio de animación en forma de repositorio**: 99 "estilos" documentados + un toolkit de render/audio + guías de dirección, para que un agente escriba el código de un corto (canvas/three.js), le ponga voz y música, y lo monte con ffmpeg.

---

## 1. Qué es (y qué no es)

**Qué es.** Una *skill* para agentes de código (Claude Code y similares) que enseña al agente a **dirigir y producir un cortometraje 100 % generado por código**:

- No hay modelo de vídeo ni stock footage. Cada fotograma es una función del tiempo en una página web.
- El repo aporta tres cosas: (1) **estilos** (`STYLE.md`: invariantes visuales/sonoros), (2) **herramientas** (`core/`: render headless, TTS, ASR, sampler, foley, mux), (3) **guías de oficio** (`DIRECTOR.md`, `TECHNIQUE.md`).
- El usuario elige estilo + tema; el agente escribe el guion técnico (`TREATMENT.md`), dibuja, puntúa, mezcla y entrega `<nombre>.mp4` + `poster.jpg` + `.srt` + `CREDITS` + `build.sh`.

**Qué NO es.**

- No es un generador de vídeo por IA. Si esperas "prompt → vídeo", esto no es eso: el resultado depende de cuánto código bien escrito produzca el agente.
- No es un editor de vídeo (recortar, convertir, subtitular material ajeno): su propio `SKILL.md` lo excluye explícitamente.
- No es un paquete npm/pip instalable: es un repo que la skill clona y **auto-actualiza** en `~/lemo-opuscar`.

---

## 2. Arquitectura del repositorio

```
lemo-opuscar/
├── AGENTS.md          # punto de entrada para agentes: rutas, flujo, 99 estilos listados
├── DIRECTOR.md        # oficio: brief, story, treatment, look, sonido, ritmo, cámara, checks, copyright, mapas
├── TECHNIQUE.md       # construcción: pipeline, requisitos, TTS, música, mezcla, revisión, 3D
├── MY-STYLES.md       # convertir un estilo de la librería en "tuyo" o crear uno desde cero
├── MAINTAINING.md     # (solo mantenedores) añadir estilos a la librería
├── LICENSE / LICENSES/ / REUSE.toml   # licencia desglosada por ruta + versión REUSE legible por máquina
├── core/              # el toolkit real
│   ├── render/        # still.mjs, video.mjs, events.mjs, readcheck.mjs, sheet.py, srt.py, mux.sh
│   ├── tts/           # tts.py (Kokoro offline), tts_zh.py (edge-tts online), asr_check.py (faster-whisper)
│   ├── audio/         # sfx.py (foley procedural), sampler.py (librerías de samples), pluck.py (Karplus-Strong)
│   ├── three/post.js  # DOF físico, GTAO, bloom, grade, supersampling 2×
│   ├── post/crt.js    # pase CRT/VHS sobre canvas 2D
│   ├── fonts/, assets/ (HDRIs CC0), lib.js (math/easing/PRNG con semilla)
├── styles/<slug>/     # 99 estilos: STYLE.md + DEMO.md + demo/ (solo bajo demanda) + poster.jpg
├── plugin/
│   ├── .claude-plugin/plugin.json
│   └── skills/lemo-opuscar/{SKILL.md, scripts/setup.sh}
├── .claude-plugin/marketplace.json    # marketplace "lemolab"
└── tools/             # fetch.sh (assets), directorio/gallery, publish/release (mantenedores)
```

Notas de arquitectura que importan:

- **Clon disperso por diseño.** `setup.sh` aplica un *sparse-checkout no-cone* que excluye `styles/*/demo/`, `styleboard/`, `docs/readme/` y los `poster.jpg`. Es decir: **los prompts de estilo se descargan siempre, el código de los demos no** (se pide con `setup.sh demo <slug>`). Mantiene el clon ligero (~tens of MB) frente a los ~4.000 archivos del repo completo.
- **Clon autogestionado.** Si el clon lleva `lemo.managed=true`, cada `setup.sh` hace `fetch --depth 1 origin main` + `reset --hard FETCH_HEAD`. Consecuencia práctica: **la librería se auto-actualiza y no conviene "pinnear" versión** ahí; si necesitas reproducibilidad, usa tu propio clon/fork y no dejes que la skill lo gestione.
- **Instalación por capas con marcadores de checksum** (`node_modules/.lemo-ok`, `.venv/.lemo-core`) y **lock** (`.lemo-deps.lock`) para que dos sesiones no se pisen al instalar.

---

## 3. Instalación

Tres vías, de menos a más manual:

| Vía | Comandos | Para quién |
|---|---|---|
| Plugin de Claude Code (recomendada) | `claude plugin marketplace add lemomo-ai/lemo-opuscar` · `claude plugin install lemo-opuscar@lemolab` | uso diario; la librería vive en `~/lemo-opuscar` y los films en la carpeta donde estés |
| Skill manual | copiar `plugin/skills/lemo-opuscar/` a la carpeta de skills del harness | otros agentes (Codex, Cursor, etc.) |
| Clon del repo | `git clone … && claude` | trastear, contribuir, o usar `films/<name>/` dentro del repo |

Después, una sola vez por máquina:

```sh
sh ~/lemo-opuscar/plugin/skills/lemo-opuscar/scripts/setup.sh        # clona/actualiza y dice qué falta + LIB=<path>
sh …/setup.sh deps                # core: npm (playwright-core, three), chromium-headless-shell, .venv (~350 MB)
sh …/setup.sh deps voice          # +0,55 GB: Kokoro, edge-tts, faster-whisper (+145/480 MB de Whisper al primer check)
sh …/setup.sh deps music          # +140 MB: numba para pluck.py
```

**Requisitos del sistema (los instala el humano, no la skill):** Node 20+, **ffmpeg 7+** (Ubuntu 24.04 trae 6.1: hay que poner un build estático), Python 3.11+ o `uv`. Los estilos 3D/shader quieren GPU real: en VMs/CI hay que forzar `LEMO_ANGLE=swiftshader` (software, lento).

---

## 4. Cómo trabaja el agente (flujo real)

1. **Start** (`AGENTS.md`): si no hay petición, pregunta idioma y ofrece las 4 puertas de entrada (estilo de librería / personalizar estilo / estilo propio / estilo guardado en `~/lemo-my-styles/`). Mira primero los estilos propios del usuario.
2. **Elegir estilo**: por nombre inglés/chino o por carpeta; si no elige, propone 2–3 y lista los 99 en el chat + enlace a la galería.
3. **Brief en UN solo mensaje**: dudas del tema, material propio (voz, música, fotos, logos, fuentes, datos), idioma, si quiere *storyboard* antes. Antes de preguntar ejecuta `setup.sh` y `gen_image.py --check`, y arranca `setup.sh deps` en segundo plano.
4. **`TREATMENT.md` obligatorio antes de abrir el demo**: tres estructuras candidatas, elección, tono, ritmo. El `DEMO.md`/código del demo se lee *después* y **solo para aprender técnica** (motor de pinceles, rig, shader, mezcla), nunca su historia, planos ni timeline. Regla de control de originalidad: **mínimo 4 de 6 aspectos deben diferir** del demo (estructura, apertura, plano firma, recorrido de cámara, forma de la partitura, cierre).
5. **Look**: renders de prueba (`still.mjs`) comparados contra `STYLE.md`; storyboard solo si se pidió (y ahí sí se detiene a esperar aprobación).
6. **Producción**: voz → check ASR → partitura (en paralelo) → animación → mezcla → render → mux.
7. **Auto-revisión y entrega**: contact sheets cada 1–2 s, tiras de 0,2 s en acciones clave, `ffmpeg ebur128`/`blackdetect`, una pasada completa con sonido, **una sola ronda de correcciones**, y lista de entrega cerrada (mp4, poster, srt, TREATMENT, CREDITS, build.sh).

---

## 5. La idea técnica central: "la página es el fotograma"

Cada film es una carpeta con un `index.html` que cumple un contrato mínimo:

```js
window.DUR   = 54.2;                 // duración en segundos
window.render = (t) => { … };        // dibuja el fotograma t; DETERMINISTA y sin estado
window.READY = true;                 // cuando fuentes e imágenes están cargadas
window.EV    = [{t, type, …}];       // opcional: eventos para foley/música
window.TEXTS = (t) => [{id, text, x0, y0, x1, y1, pass?}];  // opcional: para readcheck
```

Sobre eso, `core/render/` es Playwright + Chrome headless:

| Herramienta | Qué hace | Detalle interesante |
|---|---|---|
| `still.mjs` | JPEGs de revisión en tiempos dados o `--range a:b:step` | falla con exit 1 ante error de página o de script |
| `video.mjs` | todos los fotogramas → mp4, `--workers` hasta 6 | capturas JPEG + un navegador por worker + grano añadido en ffmpeg (en la página el grano haría el vídeo incomprimible) |
| `events.mjs` | exporta `{dur, ev}` de la página a JSON | una sola línea de tiempo alimenta imagen, música, foley y subtítulos |
| `readcheck.mjs` | comprueba **tiempo de lectura** de cada texto en pantalla | CJK ÷4,5 cps + latino ÷15 cps + 1,5 s; `pass:true` para textos que no se leen |
| `mux.sh` | mux + master | `loudnorm` a **−14 LUFS** y true peak ≤ −1 dBTP, reintenta el AAC bajando el techo, grano, nunca deja archivo parcial |

Calidad de ingeniería que se nota: determinismo exigido (nada de `Date.now()`, `Math.random()` sin semilla), paso a 12 fps ("on twos") para estilos stop-motion/cel manteniendo cámara y luz suaves, una única función mundo→pantalla para efectos que siguen a un sujeto, y detección de contexto WebGL perdido (si no, salen fotogramas en blanco y no te enteras).

**Audio:** voz Kokoro (offline, muchas voces; chino offline plano) o edge-tts (online, voces neuronales de Microsoft) → **verificación automática línea a línea** con faster-whisper (inglés palabra por palabra; chino/ja/ko por similitud de caracteres ≥0,92, y **falla si un número se oye distinto**) → partitura desde librerías de samples libres (VSCO 2 CE, VCSL, FreePats, Karoryfer, Salamander) o modelado físico (`pluck.py`) → foley procedural (`sfx.py`) → compresión de la voz y balance por RMS (voz ~10 dB sobre la música).

**Subtítulos:** `.srt` desde `cues.json` **y** rótulos quemados en la página; regla molesta pero útil: si los subtítulos van quemados, el `.srt` se llama `subtitles_<lang>.srt` para que el reproductor no los duplique.

---

## 6. Los 99 estilos

15 categorías por "aspecto de la imagen": Edit & Documentary (8), Painting & Illustration (5), Sketch & Board (7), Traditional Crafts (7), Print & Printmaking (8), Graphic & Type (8), Line Diagrams (8), Cartoons (6), Games (4), Film & Tape (5), Screens & Interfaces (6), Light & Lines (5), 3D & Miniature (8), Instruments & Evidence (8), Data & Maps (6). Galería con film de demostración por estilo: <https://lemomo-ai.github.io/lemo-opuscar/> (y `/zh/`).

Cada estilo trae `style.json` (metadatos: nombre en/cn, categoría, film, tema, duración, `uses`), `STYLE.md` (invariantes: esencia y qué **no** es, materiales/render, lógica de color, tipografía y subtítulos, calidad de movimiento, gramática de cámara, paleta sonora, movimientos nativos, errores típicos), `DEMO.md` (cómo se hizo el demo) y `demo/` (código, bajo demanda).

Ejemplo real (extracto de `styles/ink-wash/STYLE.md`): cinco tonos de tinta con opacidades fijas (焦 .96, 浓 .82, 重 .60, 淡 .34, 清 .16), un único bermellón `#B02E22` solo para el sello y un acento, figuras a 12 fps, papel procedural (nunca una textura), subtítulos como 题跋 en serif itálica clásica. Ese nivel de concreción es lo que hace que "un estilo" funcione con distintos temas.

**Solo 3 estilos necesitan generador de imágenes** (marcados ✦, `"needs": ["image-generation"]`): Manga Panels, Text Flash Cuts, Comic History Cartoon. La librería **no incluye** generador: usa el Codex CLI del usuario (`codex login`) o cualquier otra herramienta. Sin generador, esos tres no arrancan (y prohíbe explícitamente "dibujar personajes de relleno en código").

---

## 7. Coste real y requisitos de máquina

| Concepto | Magnitud |
|---|---|
| Tiempo de un film | **30–60 min** de agente + bastante cuota de tokens (lo dice el propio README) |
| Disco (core) | ~350 MB (npm + headless shell + `.venv`) |
| Disco (voice) | +0,55 GB (+ Whisper: 145 MB inglés / ~480 MB chino) |
| Disco (music) | +140 MB |
| Samples de una partitura | 70–400 MB por librería, descargados al renderizar (o `fetch.sh instruments <lib>` antes) |
| Salida | 1920×1080 @24 fps (algunos estilos 30 fps); `--size WxH` para vertical |
| Hardware | 2–6 workers de Chromium en paralelo; GPU real para 3D/shader |

Comprobación en el sandbox donde se hizo este análisis (no es una máquina de producción): Node 22 ✅, Python 3.11 ✅, **ffmpeg ausente ❌**, sin `/dev/dri` (sin GPU), 2 vCPU / 3 GB RAM ❌, y **CDN de Playwright y PyPI no accesibles** → aquí **no se puede instalar ni renderizar**. `git clone` + `github.com` sí funcionan. Traducción: para usarlo, hace falta una máquina con ffmpeg 7+, ~10 GB libres y (idealmente) GPU, o aceptar `LEMO_ANGLE=swiftshader` con renders lentos.

---

## 8. Licencia: lo que hay que tener claro antes de usarlo

Es lo más delicado del repo, y está redactado con cuidado (LICENSE + LICENSES/ + REUSE.toml):

| Material | Licencia |
|---|---|
| Código (`core/`, `tools/`, `plugin/`, demos) | **MIT** |
| Documentación (`*.md`, incluidos los `STYLE.md`, `DEMO.md` y los prompts de imagen) | **CC BY-NC 4.0** |
| Films y fotos de demo del proyecto | **CC BY 4.0** (con atribución) |
| Fuentes, samples, música, HDRI, datos, footage de terceros | su propia licencia, la de cada `CREDITS` |
| Clawd (personaje naranja), marcas e interfaces de terceros, 6 pistas de voz TTS comerciales | **sin licencia**: excluidos expresamente |

Dos claves prácticas:

1. **Los films que hagas son tuyos, comerciales incluidos y sin obligación de crédito.** Usar la skill para producir no te obliga a atribuir. (Lo que sí arrastra obligaciones son los samples CC BY, fuentes OFL, etc., que van en `CREDITS`.)
2. **La documentación es CC BY-NC, pero hay un permiso adicional explícito**: puedes leerla, seguirla, copiarla y adaptarla para hacer tus films (también comerciales y de cliente) e incluirla en los archivos del proyecto. Lo que **no** cubre ese permiso es redistribuir o vender la documentación (o versiones adaptadas) más allá de tu equipo/cliente: eso exige licencia comercial (`lemomo.studio@gmail.com`). O sea: **usar sí, revender la librería no**.

Además, las guías incorporan políticas de contenido propias que el agente obedecerá (p. ej. `DIRECTOR.md` §13 sobre mapas: nada de fronteras salvo que el film trate de ellas, y reglas cartográficas específicas de China con datos de "China view"). Y §12: las referencias enseñan gramática, no se copian personajes, planos, logos ni melodías; los tres demos-fan de personajes reales no deben trasladar esos nombres a los films del usuario.

---

## 9. El punto débil para nosotros: el español

La librería es bilingüe **inglés/chino**, y la cadena de voz está construida para esos dos:

| Pieza | Inglés | Chino | Español |
|---|---|---|---|
| `tts.py` (Kokoro, offline) | ✅ muchas voces `af_/am_/bf_/bm_` | ✅ `lang: cmn` (plano) | ⚠️ no documentado; Kokoro soporta más idiomas pero aquí no se ofrece ni se prueba |
| `tts_zh.py` (edge-tts, online) | — | ✅ voces neuronales | ⚠️ técnicamente `es-ES-*` existe en edge-tts, pero no está soportado/documentado |
| `asr_check.py` (verificación) | exacta, palabra por palabra | similitud ≥0,92 | ⚠️ `--lang auto` decide entre en/zh/ja/ko: **español caería en el camino inglés y fallaría** |
| `readcheck.mjs` | 15 cps latinos | 4,5 cps CJK | ✅ el latino sirve |
| Nombres de estilo, galería, docs | ✅ | ✅ | solo inglés/chino |

**Consecuencias y decisión propuesta** (no bloquea, pero hay que elegir):

- **D (recomendada): TTS en español generado por el agente**, fuera de la librería (la voz sintética del propio harness), un WAV por línea con la misma estructura que `core/tts/tts.py` produce (`<id>.wav` + `dur.json`). `mix.py` los consume igual: no se toca `core/` ni se rompe ninguna actualización. Límites prácticos: ~10 clips por turno, ≤1.500 caracteres por clip → un film de 25–40 s cabe en 3–6 clips; y hay que **medir la duración real** de cada WAV para ajustar la timeline (no se puede asumir la estimación de Kokoro). En `CREDITS` se declara la herramienta de voz usada y que es sintética.
- **A: voz en español aportada por el usuario** (una grabación propia, o generada fuera con cualquier TTS y metida como WAV). Los subtítulos van en español. Se conservan las ventajas de la librería (imagen, música, mezcla) y se evita tocar `core/`.
- **B: voz en inglés/chino** con narrador TTS nativo, subtítulos en español. Cero fricción técnica, peor producto para audiencia hispana.
- **C: parchear `core/tts/`** para edge-tts `es-ES-ElviraNeural`/`es-ES-AlvaroNeural` y añadir `es` al ASR. Es poco código (decenas de líneas), pero **te saca del soporte de la librería** y de sus checks; si se hace, va en un fork/`core/` local, no en el clon gestionado (que se resetea con cada `setup.sh`).
- En los tres casos: hablarle al agente en español funciona (la skill respeta el idioma del usuario), pero los **nombres de estilo son en inglés o chino** — se aceptan por nombre de carpeta (`ink-wash`, `dataviz`, `silent-film`…).

---

## 10. Riesgos, fricciones y cosas a vigilar

1. **Auto-actualización silenciosa** del clon gestionado (`reset --hard origin/main`). Cambia el comportamiento entre sesiones; nada de "pinnear" ahí.
2. **Requiere ffmpeg 7+**: el fallo típico en Ubuntu 24.04 (6.1) es que `mux.sh` rechaza el audio por longitud mal reportada. No es un fallo del film, es la versión.
3. **WebGL en VMs**: adapter virtual → contexto que se crea y se pierde → fotogramas en blanco. Solución: `LEMO_ANGLE=swiftshader` (lento) o GPU real.
4. **Coste/tiempo**: 30–60 min y tokens por film; las librerías de samples se descargan con el render si no se pre-descargan (`sampler.py --need mix.py` al principio del `build.sh`).
5. **Degradación del "no copies el demo"**: la regla 4-de-6 la cumple el agente por disciplina, no por código. Con un modelo flojo, lo que saldrá es el demo del estilo con otro texto (el propio repo lo admite: "otros modelos pueden no reproducir los estilos bien; úsese con cuidado", y recomienda `effort: high`).
6. **Concentración de la cadena de suministro**: el clone + Chromium + pip + Hugging Face + GitHub Releases, todo desde el mismo repo. Si trabajas en entorno regulado, es un punto a auditar (peor aún: un LLM sin sandbox ejecutando `setup.sh` y `build.sh` de un tercero). Recomendación: instalarlo **tú** una vez, y dar al agente solo el `LIB=`.
7. **Políticas editoriales embebidas** (mapas/China, copyright): si el film no las necesita, ignóralas; si toca mapas, revísalas antes de publicar.

---

## 11. Qué nos interesa de verdad para *este* repo (Drive CLI)

Lemo-Opuscar es un **buen patrón de referencia** para nuestra skill `google-drive`, aunque el dominio no tenga nada que ver:

| Idea suya | Traslado a `skills/google-drive/` |
|---|---|
| `SKILL.md` corto (≈40 líneas) que delega en `AGENTS.md` + guías | ya lo hacemos: `SKILL.md` → adaptador |
| `setup.sh` idempotente, con **marcador de checksum** y **lock** para no pisarse entre sesiones | nuestro `setup` reinstala siempre: un marcador por versión+SHA-256 evitaría descargas repetidas y carreras |
| `setup.sh` imprime **todo** lo que falta de golpe (`miss=" ffmpeg7+(found 6.x)"`) | nuestro `doctor` podría agrupar carencias en una sola pasada con causa+remedio |
| Códigos de salida documentados por herramienta (0/1/2/3/4) y mensajes que dicen *qué hacer* | ya tenemos `0/2/3/4/5/130`; documentarlos en una tabla como la suya |
| Separación estricta `core/` (nunca se edita para un film) / `styles/` / carpeta del proyecto | equivalente: `scripts/` (adaptador) vs. carpeta de trabajo del usuario vs. `~/.config/gdrive3/` (credenciales, intocables) |
| Regla "no inventes IDs; no afirmes éxito sin `ok: true`" | ya está en nuestro `AGENTS.md` — refuerza el mismo criterio |
| `CREDITS` + `FACTS.md` obligatorios si el film afirma hechos | útil si algún día generamos informes a partir de ficheros de Drive: cada dato con su `fileId`/URL |
| `readcheck` (verificar legibilidad/tiempo) y `asr_check` (verificar que la voz dice lo escrito) | filosofía: **verificar el resultado, no la intención**. Nuestro equivalente es validar `ok:true` + `list` posterior tras un `upload` |

Y una sinergia obvia: **Drive como fuente de material**. Fotos (`/GoogleDrive download`), datos (`export` a CSV), logos, música o la propia grabación de voz del usuario pueden ser la entrada del film; y el resultado (`<nombre>.mp4`, `poster.jpg`, `CREDITS`) se puede dejar en Drive con `upload`. Ese "puente Drive ⇄ estudio" es probablemente el uso que le vamos a dar.

---

## 12. Plan de adopción propuesto

**Fase 0 — decidir (hoy).** Idioma de la voz (A/B/C del §9) y si el primer film es interno o de cliente (afecta a `CREDITS`).

**Fase 1 — preparar la máquina (una vez, lo hace un humano).**
```sh
node -v   # ≥20
ffmpeg -version | head -1   # ≥7 (si es 6.x: build estático)
python3 -V # ≥3.11
git clone https://github.com/lemomo-ai/lemo-opuscar.git ~/lemo-opuscar
sh ~/lemo-opuscar/plugin/skills/lemo-opuscar/scripts/setup.sh
sh ~/lemo-opuscar/plugin/skills/lemo-opuscar/scripts/setup.sh deps voice
python3 ~/lemo-opuscar/core/image/gen_image.py --check   # solo si el estilo lleva ✦
```
Verificación mínima antes de comprometerse: renderizar un `still` del demo de un estilo 2D (p. ej. `ink-wash`) y comprobar que no sale en blanco (WebGL/GPU correctos).

**Fase 2 — film piloto (1 h).** Estilo 2D sin ✦ y sin GPU fuerte (`ink-wash`, `dataviz`, `blueprint`, `risograph`…), 20–30 s, tema propio, **sin voz TTS en español**: o sin narración (solo rótulos + música) o con una grabación del usuario. Criterio de éxito: mp4 a −14 LUFS, sin fotogramas negros, `readcheck` en verde, `CREDITS` completo.

**Fase 2b — voz en español sin tocar la librería.**

Ya probado (opción **D** del §9): los WAV se generan fuera de la librería con la forma de datos de `core/tts/tts.py` y `mix.py` los consume igual. Ejemplo funcional en [`demo-es/`](../demo-es/README.md): 4 líneas, duraciones medidas, `dur.json` y narración completa de 19,36 s.

**Fase 3 — integrar con Drive.** Bajar material real por la skill de Drive → producir → `upload` del mp4 + poster. Documentar ese flujo aquí (`docs/`), porque es nuestro diferencial.

**Fase 4 — solo si hace falta.** Parche local de `core/tts` para español (fork propio, nunca sobre el clon gestionado) y/o un `MY-STYLES.md` con la identidad visual de la casa.

**Prompt sugerido para el piloto** (en español, nombre de estilo en inglés):
> Haz un film de 25 segundos en el estilo `ink-wash` sobre [tu tema]. Sin narración; música y rótulos en español. Quiero ver el storyboard antes de producir. Material mío en `./material/`.

---

## 13. Qué queda sin verificar (honestidad sobre este análisis)

Leído y analizado en código y docs: sí. **Ejecutado: no.** En este entorno faltan ffmpeg 7+, GPU, ~10 GB y acceso a los CDN de Playwright/PyPI/Hugging Face, así que no he renderizado un solo fotograma ni he podido confirmar: (a) calidad real del resultado con nuestro modelo, (b) si Kokoro/edge-tts dan español aceptable, (c) tiempos de render en una máquina concreta. La Fase 1 del plan está pensada exactamente para cerrar esos tres huecos antes de prometer nada.

---

### Resumen ejecutivo

- **Vale la pena**: la separación estilo / toolkit / guías es sólida, el contrato `render(t)` es elegante, y los checks automáticos (readcheck, ASR, loudness, blackdetect) son más de lo que suele traer este tipo de repo.
- **No es magia**: es un agente escribiendo un motor de animación por film. La calidad sigue al modelo; con uno flojo sale "el demo con otro texto".
- **Coste honesto**: 30–60 min y bastantes tokens por film, ~1,5 GB de instalación, ffmpeg 7+, GPU recomendable.
- **Licencia**: usar (incluso comercial) sí; los films son tuyos; redistribuir/vender la documentación no.
- **Nuestro hueco**: el español hay que resolverlo por fuera (voz del usuario) o con un parche local; y el puente con Drive (material de entrada, entregables de salida) es la razón por la que tiene sentido tener las dos skills en la misma caja de herramientas.
