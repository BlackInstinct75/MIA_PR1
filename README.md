---
title: "PORTAM & Asociados — Asistente Jurídico"
emoji: ⚖️
colorFrom: indigo
colorTo: gray
sdk: gradio
sdk_version: "5.12.0"
python_version: "3.12"
app_file: app.py
pinned: false
---

# PORTAM & Asociados Abogados — Asistente de Triaje Jurídico e Informes Preliminares

Agente basado en modelos de lenguaje que asiste a los letrados de **PORTAM & Asociados** en
la fase inicial de estudio de un caso laboral: localiza la normativa aplicable mediante
**RAG**, recupera los criterios internos del despacho, calcula plazos e indemnizaciones con
herramientas deterministas y **genera de forma autónoma un borrador de informe preliminar**
listo para revisión profesional.

Es un agente **con supervisión humana por diseño**: prepara trabajo, no decide. No emite
dictámenes, no se dirige al cliente y no sustituye el criterio del abogado.

| Entregable | Enlace |
|---|---|
| Repositorio | este repositorio |
| Agente desplegado (Hugging Face Space) | `https://huggingface.co/spaces/<usuario>/portam-asistente-juridico` — *(sustituir tras el despliegue)* |
| Vídeo de demostración | `[pendiente de enlace]` |
| Trazas públicas de Langfuse | ver [§8.2](#82-trazas-públicas) |

---

## 1. Caracterización y utilidad del procesamiento del lenguaje natural

### 1.1 Qué es el PLN y qué papel juega aquí
El Procesamiento del Lenguaje Natural (PLN) es la disciplina de la inteligencia artificial
que permite a un sistema **comprender, estructurar y generar lenguaje humano** de forma útil
y contextualizada. En este proyecto el PLN no se usa como un chatbot genérico, sino como una
**cadena de cuatro capacidades** que se encadenan sobre un texto libre escrito por un letrado:

1. **Representación semántica densa (embeddings).** Cada fragmento del corpus legal se
   convierte en un vector; la consulta también. La recuperación se hace por **similitud de
   significado**, no por coincidencia de palabras. Esto permite que *"me han echado sin avisar
   estando de baja"* recupere el artículo sobre nulidad del despido discriminatorio aunque no
   comparta ni una palabra clave con el texto legal.
2. **Recuperación aumentada (RAG).** El modelo no responde de memoria: recibe los fragmentos
   recuperados y se le obliga a **citar la fuente** (`data/...`) o a declarar
   `[SIN RESPALDO EN CORPUS]`. Es el mecanismo que impide que un asistente jurídico inventa
   artículos.
3. **Razonamiento instruccional.** Un modelo *instruct* con *tool calling* interpreta la
   consulta, decide qué herramienta usar en cada paso, ordena los hechos y redacta una salida
   estructurada y auditable.
4. **Clasificación con modelo de decisión.** Antes de razonar, un clasificador con salida
   estructurada (`DecisionTriaje`) estima dos cosas: si la consulta está dentro del ámbito
   cubierto y cuál es su urgencia. Permite **no gastar el flujo completo** en lo que no
   procede y **escalar de inmediato** lo urgente.

### 1.2 Por qué el PLN es útil en este caso concreto
En un despacho, antes de redactar una demanda el letrado dedica horas a **triaje documental
repetitivo**: identificar artículos aplicables, comprobar plazos de caducidad, verificar
protocolos internos y ordenar los hechos. Es un trabajo de **lenguaje sobre documentos**, que
es exactamente el dominio del PLN, y tiene cuatro características que lo hacen idóneo:

- **Brecha léxica.** El cliente habla en lenguaje coloquial; la norma, en lenguaje técnico.
  Los embeddings salvan esa distancia; una búsqueda por palabras clave no.
- **Coste del error alto.** Inventar un artículo es inaceptable. El anclaje documental (RAG)
  convierte una alucinación potencial en una cita verificable o en un hueco declarado.
- **Tarea acotada y verificable.** No se pide "asesorar", se pide *localizar, calcular y
  ordenar*. Cada salida es comprobable por un humano en minutos.
- **Volumen y repetición.** El mismo esquema de triaje se repite en cada expediente; automatizar
  la parte mecánica libera tiempo para el análisis jurídico de fondo.

**Tarea que resuelve:** dado un relato de hechos, producir un borrador de informe preliminar
con hechos ordenados, cuestiones jurídicas, normativa localizada y citada, plazos calculados,
riesgos y próximos pasos.

**Qué NO resuelve:** no califica definitivamente el despido, no decide la estrategia procesal,
no valora prueba, no firma escritos y no se comunica con el cliente.

### 1.3 Decisiones que quedan en manos de una persona
El diseño es explícitamente *human-in-the-loop*. Ver [§4](#4-human-in-the-loop-qué-decide-la-persona).

---

## 2. Arquitectura del agente

```mermaid
flowchart TD
    U["Letrado — PORTAM & Asociados"] -->|Hechos del caso| UI["Interfaz Gradio (app.py)"]
    UI --> CLS{"Clasificador de decisión<br/>DecisionTriaje<br/>ámbito + urgencia"}

    CLS -->|Fuera de ámbito| OOS["Derivación controlada<br/>sin informe, sin citas"]
    CLS -->|En ámbito| AG["DeepAgent<br/>LLM instruct vía OpenRouter"]

    AG <-->|system prompt + skills| SK["Skills del despacho<br/>triaje_urgencia<br/>redaccion_informe<br/>calculo_indemnizaciones"]
    AG <-->|Tool 1: RAG| VDB[("ChromaDB<br/>derecho_laboral + protocolos_internos")]
    AG -->|Tool 2: cómputo de plazos| CAL["calcular_plazo_dias_habiles<br/>(festivos + regla de agosto)"]
    AG -->|Tool 3: cuantificación| IND["calcular_indemnizacion_despido<br/>calcular_reclamacion_horas_extra"]
    AG -->|Tool 4: acción autónoma| FILE[("guardar_informe_preliminar<br/>informes_preliminares/EXP_*.md")]

    AG -.->|spans, tokens, latencia| LF["Langfuse<br/>observabilidad"]
    FILE --> HITL["Revisión humana del letrado<br/>validación y estudio de fondo"]
    HITL -->|valida / corrige| UI

    style CLS fill:#e8eaf6,stroke:#3949ab
    style AG fill:#e0f2f1,stroke:#00695c
    style FILE fill:#fff8e1,stroke:#f9a825
    style LF fill:#fce4ec,stroke:#ad1457
```

**Flujo de una consulta:**

1. `app.py` valida la entrada y llama a `ejecutar_triaje()`.
2. El **clasificador** (`DecisionTriaje`, salida estructurada) decide ámbito y urgencia. Si
   está fuera de ámbito, se devuelve una derivación **sin** generar informe ni citar normas.
3. El **DeepAgent** recibe los hechos, el área, la fecha y la urgencia detectada.
4. El agente **busca** en el corpus (RAG) antes de citar, **calcula** plazos e importes con
   herramientas deterministas y **guarda** el borrador `.md` en disco.
5. `app.py` lee el fichero generado, lo muestra, permite descargarlo y publica el enlace a la
   traza de Langfuse.
6. El letrado **valida o corrige**. Nada tiene efectos jurídicos sin esa validación.

---

## 3. Detalles técnicos

### 3.1 Modelo de lenguaje
- **Proveedor:** OpenRouter (`https://openrouter.ai/api/v1`).
- **Modelo por defecto:** `anthropic/claude-haiku-5.5`, configurable con `OPENROUTER_MODEL`.
- **Por qué este modelo:** se comparó con `openai/gpt-4o-mini` sobre los mismos casos. Haiku
  5.5 respetó mejor las reglas críticas del dominio (no inventar plazos de caducidad cuando
  no hay despido, cuantificar siempre con la herramienta, declarar huecos de información) a
  un coste por token inferior. Cualquier modelo instruct con *tool calling* sirve: basta
  cambiar la variable de entorno.
- **Requisito:** modelo *instruct* con soporte de *tool calling* (el agente orquesta
  herramientas) y salida estructurada para el clasificador.
- **Embeddings:** `openai/text-embedding-3-small` vía el endpoint `/embeddings` de OpenRouter,
  configurable con `OPENROUTER_EMBEDDING_MODEL`.
- **Parámetros:** `temperature=0.1` en el agente (estabilidad y fidelidad a las fuentes) y
  `temperature=0.0` en el clasificador (determinismo).

### 3.2 Herramientas (tools)
| Herramienta | Tipo | Qué hace |
|---|---|---|
| `buscar_normativa_y_criterios` | Lectura | Búsqueda semántica en el corpus (ChromaDB) con metadatos de fuente y sección. Obligatoria antes de cualquier cita. |
| `calcular_plazo_dias_habiles` | Cálculo | Suma días hábiles procesales excluyendo sábados, domingos y **festivos nacionales**; aplica la regla de agosto del art. 43.4 LRJS (agosto hábil en despido). |
| `calcular_indemnizacion_despido` | Cálculo | Indemnización con doble tramo de la DT 11.ª ET (45 días/año hasta 11/02/2012 y 33 días/año después), topes de 720 días y 24 mensualidades. |
| `calcular_reclamacion_horas_extra` | Cálculo | Importe de horas extra con recargo de convenio e interés por mora del 10 % (art. 29.3 ET). |
| `guardar_informe_preliminar` | **Acción autónoma** | Escribe el borrador en `informes_preliminares/EXP_<fecha>_<slug>.md` y devuelve la ruta. |

> Si el modelo no invocase `guardar_informe_preliminar`, el orquestador materializa el
> borrador con el texto final. La acción autónoma se ejecuta siempre y ningún informe se
> pierde en silencio (garantía determinista, no dependiente del criterio del modelo).

Las calculadoras son **deterministas**: evitan que el modelo haga aritmética (la principal
fuente de errores en asistentes jurídicos) y hacen que el resultado sea reproducible y
auditable.

### 3.3 Fuentes de datos (corpus)
`data/` se indexa automáticamente; la primera carpeta define la rama:

| Ruta | Contenido |
|---|---|
| `data/derecho_laboral/01_et_extincion_despido.md` | Arts. 49-59 ET: despido disciplinario, objetivo, colectivo, improcedente, caducidad |
| `data/derecho_laboral/02_et_tiempo_trabajo_y_jornada.md` | Arts. 34-38 ET: jornada, horas extra, vacaciones, guarda legal |
| `data/derecho_laboral/03_et_salario_y_liquidacion.md` | Arts. 26, 29, 33 ET: salario, interés por mora, reclamación de cantidad |
| `data/derecho_laboral/04_suspension_it_y_discriminacion.md` | IT (arts. 45/48 ET, LGSS) y discriminación por enfermedad (Ley 15/2022) |
| `data/derecho_laboral/05_lrjs_plazos_y_procedimiento.md` | LRJS: conciliación previa, días hábiles, agosto, demanda |
| `data/protocolos_internos/*.md` | Criterios del despacho: triaje, informe, plazos, protección de datos |
| `data/festivos/festivos_nacionales.json` | Calendario de festivos nacionales (2026-2027) |

**Límites declarados:** no hay convenios colectivos, normativa autonómica ni jurisprudencia
indexados. El agente debe advertirlo cuando el caso dependa de ellos.

### 3.4 Skills
Tres skills en Markdown se inyectan en el *system prompt* (`skills/`):
`triaje_urgencia` (umbrales de urgencia y escalado), `redaccion_informe` (estructura y estilo
obligatorios del borrador) y `calculo_indemnizaciones` (reglas de cuantificación y errores a
evitar). Son texto versionado, no código: se pueden ajustar sin tocar el agente.

### 3.5 Observabilidad (Langfuse)
- `CallbackHandler` de Langfuse conectado a **todas** las llamadas del clasificador y del
  agente, con trazas anidadas por herramienta.
- Metadatos por ejecución: `langfuse_session_id`, `langfuse_user_id` y
  `langfuse_tags` (área jurídica).
- `flush()` al final de cada consulta para que la traza esté disponible al instante y el enlace
  se pueda mostrar en la interfaz.
- Si faltan credenciales, la app **sigue funcionando** y avisa de que no se está trazando.

---

## 4. Human-in-the-loop: qué decide la persona

| Actividad | Agente | Letrado |
|---|:---:|:---:|
| Ordenar y resumir los hechos | ✅ | revisa |
| Localizar y citar normativa del corpus | ✅ | verifica vigencia |
| Calcular plazos e indemnizaciones | ✅ (determinista) | valida festivos locales y suspensiones |
| Clasificar ámbito y urgencia | ✅ (propone) | decide |
| Elegir la estrategia procesal | ❌ | ✅ |
| Valorar prueba y credibilidad | ❌ | ✅ |
| Presentar papeleta, demanda o recurso | ❌ | ✅ |
| Firmar o entregar el informe | ❌ | ✅ |
| Decidir la readmisión/indemnización | ❌ | ✅ |

**Escalado obligatorio** (protocolo PT-01): plazo de caducidad en curso, indicios de
discriminación, necesidad de interpretar un convenio no indexado o documentación insuficiente.

El agente además está diseñado para **no** dar asesoramiento vinculante: el *system prompt* lo
prohíbe y todo informe termina con la advertencia de revisión profesional.

---

## 5. Puesta en marcha local

**Requisitos:** Python **3.11 o superior** (el SDK de Langfuse y Gradio 5 no soportan
versiones anteriores) y una clave de OpenRouter.

```bash
git clone <repo>
cd MIA_PR1
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env      # rellena OPENROUTER_API_KEY y las claves de Langfuse
```

Verifica el entorno (no consume tokens):

```bash
python -m scripts.verificar_sistema
```

Prueba las herramientas con un test determinista:

```bash
python -m scripts.autotest_herramientas
```

Indexa el corpus (opcional: se hace solo en la primera consulta):

```bash
python -m src.rag --forzar --consulta "despido disciplinario sin carta"
```

Lanza la interfaz:

```bash
python app.py        # http://localhost:7860
```

### Variables de entorno
| Variable | Obligatoria | Uso |
|---|:---:|---|
| `OPENROUTER_API_KEY` | ✅ | LLM y embeddings |
| `OPENROUTER_MODEL` | — | modelo del agente (def. `anthropic/claude-haiku-5.5`) |
| `OPENROUTER_EMBEDDING_MODEL` | — | modelo de embeddings |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` | — | trazas |
| `LANGFUSE_HOST` | — | región de Langfuse |
| `LANGFUSE_PROJECT_ID` | — | enlaces directos a la traza en la UI |
| `PORT` | — | puerto de Gradio (def. 7860) |

---

## 6. Despliegue en Hugging Face Spaces

1. Crea un Space con **SDK: Gradio**.
2. Sube el repositorio (el front-matter YAML de este README ya declara `sdk`, `sdk_version` y
   `app_file`).
3. En **Settings → Variables and secrets**, añade como *secrets*: `OPENROUTER_API_KEY`,
   `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` y, si quieres enlaces
   directos, `LANGFUSE_PROJECT_ID`.
4. El Space instala `requirements.txt` y arranca `app.py` en el puerto 7860.
5. Comprueba en el panel **"Estado del sistema"** de la interfaz que el corpus está indexado y
   que ambos servicios aparecen en verde.

> Los informes generados se guardan en el sistema de ficheros efímero del Space: desaparecen
> al reiniciar. Para producción habría que usar almacenamiento persistente.

---

## 7. Uso de la interfaz

1. Selecciona el **área jurídica**.
2. Indica la **fecha clave del hecho** (la fecha del despido, de la comunicación o del
   devengo). Es la base del cómputo de plazos.
3. Describe los hechos **sin datos personales identificativos** (usa `trabajador A`,
   `empresa B`).
4. Pulsa **Generar informe preliminar**.
5. Revisa el panel de **urgencia y revisión humana**, el **resumen de triaje** y el enlace a
   la **traza de Langfuse**.
6. Abre o descarga el **borrador `.md`** y valídalo.

---

## 8. Demostración y evidencias

### 8.1 Casos de demostración
Los ejemplos precargados en la interfaz cubren cinco peticiones distintas (cuatro en ámbito y
una fuera de ámbito). Reproducibles con:

```bash
python -m scripts.generar_trazas_demo
```

| # | Petición | Qué ejercita |
|---|---|---|
| 1 | Despido disciplinario por bajo rendimiento, sin expediente | Calificación, forma del despido, plazo de 20 días hábiles, indemnización de 33 días/año |
| 2 | Baja médica y descuento de horas en el finiquito | Nulidad por discriminación (Ley 15/2022), art. 20.4 y 55.5 ET, deducción no amparada |
| 3 | Despido objetivo sin preaviso ni indemnización | Arts. 52-53 ET, defecto de forma → improcedente, cálculo de indemnización |
| 4 | Horas extraordinarias impagadas | Art. 35 ET, recargo de convenio, interés por mora, prescripción de 1 año |
| 5 | Subida de renta en arrendamiento | **Derivación**: fuera de ámbito, no genera informe ni cita normas |

### 8.2 Trazas públicas
Cada ejecución produce una traza con: clasificación previa, búsquedas RAG (con fuentes),
invocaciones de herramientas, tokens, latencia y salida final.

| Caso | Enlace a la traza |
|---|---|
| 1. Despido disciplinario sin expediente | [traza 1](https://cloud.langfuse.com/trace/e6d144bede0815ca59e965247637dd45) |
| 2. Baja médica / posible discriminación | [traza 2](https://cloud.langfuse.com/trace/53726744ce7021f44a945712df457a5e) |
| 3. Despido objetivo sin preaviso ni indemnización | [traza 3](https://cloud.langfuse.com/trace/09ec77627624704c873de9c49a6debc2) |
| 4. Horas extraordinarias impagadas | [traza 4](https://cloud.langfuse.com/trace/e887142edd047f6e33fb7603b1c844e5) |
| 5. Consulta fuera de ámbito (arrendamientos) | [traza 5](https://cloud.langfuse.com/trace/8a1de492f9609eccc1311ac042eedcf9) |

En cada traza se puede ver: la clasificación previa (ámbito y urgencia), las llamadas a
`buscar_normativa_y_criterios` con las fuentes recuperadas, las invocaciones de las
calculadoras, los tokens, la latencia y el informe final.

> **Enlaces públicos:** los enlaces anteriores apuntan al proyecto de Langfuse y requieren
> sesión iniciada. Para la entrega, abre cada traza y usa `Share → Public link` (o el icono
> de compartir) y sustituye la URL por la pública.
>
> **Regenerarlas:** `python -m scripts.generar_trazas_demo` vuelve a ejecutar los cinco casos
> e imprime la tabla actualizada lista para pegar en esta sección.

---

## 9. Evaluación frente a la rúbrica

| Criterio | Cómo se cubre |
|---|---|
| **3a) Caracterización del PLN** (10 pt) | §1.1 descompone el uso del PLN en cuatro capacidades concretas (embeddings, RAG, LLM instruct, clasificador) y las conecta con el código. |
| **3d) Utilidad, tarea y decisiones humanas** (10 pt) | §1.2 justifica la utilidad y delimita la tarea; §1.3 y §4 enumeran qué decide la persona y el escalado obligatorio. |
| **3g) Diseño** (2 pt) | §2 (diagrama Mermaid), §3 (modelo, herramientas, datos, skills, observabilidad) y §4 (HITL). |
| **3g) Tareas** (2 pt) | §8.1: cuatro peticiones útiles distintas resueltas, cada una con su traza en §8.2. |
| **3g) Aplicación** (6 pt) | Interfaz Gradio (`app.py`) con panel de estado, ejemplos, descarga del informe y enlace a la traza; desplegada en Hugging Face Spaces (§6). |

**Trazabilidad de la evaluación:** `scripts/autotest_herramientas.py` comprueba de forma
determinista los cálculos (plazos, indemnizaciones, horas extra) y
`scripts/verificar_sistema.py` comprueba dependencias, corpus, skills y credenciales.

---

## 10. Limitaciones y trabajo futuro

- **Corpus limitado a Derecho Laboral estatal.** Sin convenios, normativa autonómica ni
  jurisprudencia. Ampliarlo no requiere tocar el agente: basta añadir `.md` a `data/` y
  reindexar.
- **Festivos:** solo nacionales. Los autonómicos y locales se añaden manualmente.
- **Sin memoria entre consultas:** cada ejecución es independiente. El siguiente paso natural
  es persistir expedientes y permitir consultas de seguimiento.
- **Almacenamiento efímero** en el Space.
- **Evaluación cualitativa:** falta un conjunto de casos con respuesta de referencia para medir
  precisión de recuperación y de citas (RAGAS o similar).

---

## 11. Estructura del repositorio

```
MIA_PR1/
├── app.py                        # Interfaz Gradio
├── src/
│   ├── agent.py                  # Clasificador, agente, herramientas, trazas
│   └── rag.py                    # Indexación ChromaDB + búsqueda (+ fallback léxico)
├── data/
│   ├── derecho_laboral/          # Normativa indexada
│   ├── protocolos_internos/      # Criterios del despacho
│   └── festivos/                 # Calendario de festivos
├── skills/                       # Skills en Markdown inyectadas en el prompt
├── scripts/
│   ├── verificar_sistema.py      # Comprobación de entorno
│   ├── autotest_herramientas.py  # Test determinista de cálculos
│   └── generar_trazas_demo.py    # Genera las evidencias de Langfuse
├── informes_preliminares/        # Salida del agente (no versionada)
├── requirements.txt
└── .env.example
```

---

## 12. Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| `Falta OPENROUTER_API_KEY` | `.env` ausente o vacío | Copia `.env.example` y rellena la clave |
| El panel dice "índice pendiente" | Corpus sin indexar | Pulsa **Reindexar corpus** o `python -m src.rag --forzar` |
| RAG responde "respaldo léxico" | Sin clave de embeddings o fallo del vector store | Revisa `OPENROUTER_API_KEY` y la cuota; el fallback léxico mantiene la app operativa |
| No aparece el enlace a la traza | Langfuse sin configurar | Define `LANGFUSE_PUBLIC_KEY` y `LANGFUSE_SECRET_KEY` |
| `ModuleNotFoundError` al arrancar | Dependencias desactualizadas | `pip install -r requirements.txt` |
| El agente no guarda informe | El modelo no llamó a la herramienta | Revisa la traza y el *system prompt*; el panel de urgencia lo advierte |

---

*Proyecto académico. Los informes generados son borradores de apoyo y no constituyen
asesoramiento jurídico.*
