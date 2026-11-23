# PORTAM & Asociados Abogados — Asistente Jurídico de Triaje e Informes Preliminares

Agente inteligente basado en modelos de lenguaje diseñado para asistir a los abogados de **PORTAM & Asociados Abogados** en la fase inicial de estudio de un caso. A partir de los hechos relatados por el letrado, el sistema localiza la normativa aplicable mediante **RAG**, cruza los criterios internos del despacho, evalúa la urgencia procesal y genera de forma autónoma un **informe preliminar estructurado** listo para su revisión profesional.

* **Despliegue en Hugging Face Spaces:** `[Enlace pendiente de despliegue]`
* **Vídeo demostrativo:** `[Enlace pendiente de grabación]`
* **Trazas públicas en Langfuse:**
  * Traza 1 (Consulta estándar + generación de informe): `[Enlace Langfuse]`
  * Traza 2 (Caso urgente con alerta de plazo): `[Enlace Langfuse]`
  * Traza 3 (Consulta fuera de ámbito / escalado): `[Enlace Langfuse]`

---

## 1. Fundamentación Teórica: Caracterización y Aplicación del PNL

### 1.1 Caracterización del Procesamiento del Lenguaje Natural (PNL)
El Procesamiento del Lenguaje Natural (PNL) es la disciplina de la inteligencia artificial orientada a permitir que los sistemas computacionales comprendan, interpreten, estructuren y generen lenguaje humano de forma útil y contextualizada. En sistemas modernos basados en arquitecturas *Transformer*, el PNL combina dos capacidades complementarias:
* **Comprensión semántica y recuperación densa (*Embeddings* + RAG):** Representación vectorial del significado de textos no estructurados para localizar información relevante más allá de la coincidencia literal de palabras clave.
* **Razonamiento instruccional y uso de herramientas (*LLMs Instruct* + Agentes):** Capacidad de seguir restricciones estrictas, sintetizar múltiples fuentes, decidir qué acciones ejecutar y producir salidas estructuradas auditables.

### 1.2 ¿Por qué tiene sentido aplicar PNL en este caso de uso?
En el día a día de un despacho de abogados, antes de redactar una demanda o emitir un dictamen profundo, el profesional invierte una cantidad significativa de tiempo en tareas repetitivas de **triaje documental**: identificar qué artículos de distintas leyes encajan con los hechos del cliente, verificar plazos de caducidad o prescripción y comprobar los protocolos internos del bufete.

Aplicar técnicas de PNL agéntico resulta idóneo en este escenario por cuatro motivos:
1. **Desambiguación semántica del lenguaje cotidiano al lenguaje jurídico:** El relato inicial de un caso suele formularse en lenguaje coloquial (*"me han echado sin avisar estando de baja"*), mientras que la normativa emplea terminología técnica (*despido disciplinario/objetivo, nulidad, indemnización, plazo de caducidad*). La búsqueda vectorial salva esa brecha léxica.
2. **Anclaje documental (Grounding) frente a alucinaciones:** En el ámbito legal inventar un artículo es inaceptable. Mediante *Retrieval-Augmented Generation* (RAG), el modelo queda restringido a responder y citar exclusivamente los textos legales y protocolos indexados.
3. **Automatización de tareas preparatorias sin sustituir el criterio jurídico:** El agente no dicta sentencia ni asesora directamente al cliente; actúa como un **pasante digital** que prepara un borrador de trabajo con los artículos localizados para que el abogado entre directamente en el análisis de fondo.
4. **Escalabilidad modular:** Aunque el sistema arranca especializado en **Derecho Laboral**, su arquitectura desacoplada permite incorporar progresivamente nuevas ramas (Civil/LAU, Consumo, Mercantil) añadiendo nuevos corpus documentales sin reescribir la lógica del agente.

---

## 2. Arquitectura del Sistema

El sistema sigue un patrón de **Agente con RAG, Skills especializadas, Clasificación de Decisión y Observabilidad integral**.

```mermaid
flowchart TD
    U[Abogado - PORTAM & Asociados] -->|Hechos del caso / Consulta| UI[Interfaz Web Gradio]
    UI --> CLS{Clasificador de Decisión<br/>Ámbito y Urgencia}
    
    CLS -->|Fuera de ámbito| OOS[Respuesta controlada:<br/>Sin cobertura normativa]
    CLS -->|En ámbito: Estándar o Urgente| AG[Orquestador DeepAgent<br/>LLM Instruct vía OpenRouter]
    
    AG <-->|Carga instrucciones| SK[Skills del Despacho<br/>triaje_urgencia / redaccion_informe]
    AG <-->|Herramienta 1: Búsqueda semántica| RAG[(Vector Store ChromaDB<br/>Legislación + Protocolos Internos)]
    AG -->|Herramienta 2: Cálculo procesal| CALC[Calculadora de Plazos Hábiles]
    AG -->|Herramienta 3: Acción autónoma| FILE[(Generador de Informes<br/>informes_preliminares/*.md)]
    
    AG -.->|Trazas, tokens, latencia y spans| LF[Observabilidad Langfuse]
    FILE -->|Borrador generado| HITL[Revisión Humana del Abogado<br/>Validación y estudio profundo]
    AG -->|Resumen en pantalla| UI