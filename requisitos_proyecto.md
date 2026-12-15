# Proyecto 1: Un asistente para una empresa

## Fundamentos teóricos

Muchas empresas cuentan ya con asistentes basados en modelos de lenguaje que responden dudas de clientes o trabajadores. Los más útiles no se limitan a conversar: consultan la documentación de la empresa (RAG), usan herramientas y realizan acciones, como redactar un informe, registrar una incidencia o preparar un borrador para que lo revise una persona. Es decir, son agentes.

Construir un agente que funcione en una demostración es sencillo. Construir uno en el que se pueda confiar exige además diseñarlo pensando en quién lo usa, decidir qué puede hacer por su cuenta y qué debe revisar una persona, y poder observar y evaluar lo que hace.

En este proyecto vas a diseñar y construir un agente para un caso real de empresa, aplicando lo trabajado en clase: modelos instruct, RAG, herramientas, MCP, skills, DeepAgents y trazas con Langfuse.

## Objetivos del proyecto

- Caracterizar el procesamiento del lenguaje natural.
- Explicar cuándo tiene sentido aplicar técnicas relativas al procesamiento del lenguaje natural.
- Crear un agente que resuelva una tarea concreta en un ámbito empresarial.

## Descripción del proyecto

Puedes elegir entre tres opciones. Las tres exigen los mismos conocimientos y se evalúan con la misma rúbrica, pero tienen enfoques y entregables distintos. Las opciones A y B son individuales; la opción C se realiza en equipos de 2 a 4 personas.

Puedes usar el modelo de lenguaje que quieras. Recuerda que tienes una clave de API de OpenRouter.

Sea cual sea la opción, se recomienda ver los vídeos del curso *Loop Engineering with LangChain Deep Agents*, de DeepLearning.AI (1 h 16 min, gratuitos). Explica cómo verificar el trabajo de un agente, ponerlo en marcha a partir de eventos y mejorarlo con sus trazas, que es justo lo que hace fiable a un agente.

Para clasificar peticiones, decidir cuándo interviene una persona o revisar las respuestas de tu agente, puedes usar modelos de decisión: devuelven la probabilidad de cada respuesta posible en lugar de texto, son muy baratos y algunos son gratuitos. Se explican en la etapa 4 de la práctica de agentes.

### Opción A: Asistente para una empresa

1. Elige una empresa (real o ficticia) y una tarea concreta en la que un agente ahorraría tiempo a sus trabajadores o a sus clientes.
2. Diseña el agente. Debe incluir, como mínimo:
   - una búsqueda en documentos de la empresa (RAG);
   - al menos una acción autónoma: una herramienta que haga algo además de responder (escribir un fichero, rellenar un registro, preparar un borrador, consultar un servicio externo…);
   - las trazas de su funcionamiento en una plataforma de observabilidad.
3. Redacta un documento que explique qué uso hace el agente del procesamiento del lenguaje natural y por qué es útil en este caso. Incluye el diagrama de la arquitectura del agente (puedes usar Mermaid) y los detalles técnicos: modelo de lenguaje, herramientas, fuentes de datos y qué decisiones quedan en manos de una persona.
4. Implementa el agente con el framework que prefieras. Se recomienda usar DeepAgents y Langfuse, que son los que se trabajan en clase.
5. Despliega el agente con una interfaz (Gradio, Streamlit o similar), por ejemplo en un Space de Hugging Face, y graba un vídeo corto con varias interacciones.

**Entrega:** enlace al repositorio con el documento y el código, enlace al agente desplegado, vídeo del funcionamiento y enlace público a varias trazas.

## Fecha de entrega

El proyecto se entrega el **15 de diciembre de 2026**. Ese día, cada persona o equipo hará una demostración breve en clase.

## Evaluación del proyecto

La misma rúbrica se aplica a las tres opciones.

### Criterio 3a) Se ha caracterizado el procesamiento de lenguaje natural

| Indicador | Bien | Regular | Insuficiente |
|---|---|---|---|
| **Uso del PLN (10 pt)** | Explica correctamente qué uso hace el agente del PLN (10 pt) | Explica de forma parcial qué uso hace el agente del PLN (5 pt) | No explica qué uso hace el agente del PLN o lo hace de forma incorrecta (0 pt) |

### Criterio 3d) Se ha considerado en qué casos es factible aplicar estas técnicas en la resolución de un problema

| Indicador | Bien | Regular | Insuficiente |
|---|---|---|---|
| **Utilidad del PLN (10 pt)** | Explica correctamente por qué es útil el PLN en el caso elegido, qué tarea resuelve y qué decisiones quedan en manos de una persona (10 pt) | Explica de forma parcial por qué es útil el PLN en el caso elegido (5 pt) | No explica por qué es útil el PLN en el caso elegido o lo hace de forma incorrecta (0 pt) |

### Criterio 3g) Se ha elaborado un sistema de procesamiento de lenguaje orientado a una tarea específica

| Indicador | Bien | Regular | Insuficiente |
|---|---|---|---|
| **Diseño (2 pt)** | El diseño del agente es completo y correcto, y cumple los requisitos de la opción elegida (2 pt) | El diseño del agente tiene algunos errores, es demasiado simple o no cumple algún requisito de la opción (1 pt) | El diseño es inexistente o insuficiente (0 pt) |
| **Tareas (2 pt)** | El agente resuelve correctamente tres o más peticiones útiles distintas, y las trazas lo muestran (2 pt) | El agente resuelve correctamente dos peticiones útiles distintas (1 pt) | El agente solo resuelve una petición útil o ninguna (0 pt) |
| **Aplicación (6 pt)** | El agente tiene interfaz y funciona correctamente (6 pt) | El agente tiene interfaz y funciona de manera irregular (3 pt) | El agente no tiene interfaz o no funciona correctamente (0 pt) |
