# Protocolo interno PT-02 — Estructura y estilo del informe preliminar

> Documento interno de PORTAM & Asociados Abogados.

## 1. Finalidad
El informe preliminar es un **borrador de trabajo** para el letrado. No es un dictamen, no
se entrega al cliente y no sustituye el estudio jurídico del caso.

## 2. Estructura obligatoria
Todo informe generado debe contener, en este orden:

1. **Encabezado**: expediente, fecha de generación, área jurídica, nivel de urgencia.
2. **Resumen de hechos**: reescritura neutra y cronológica de lo relatado, sin adjetivos
   valorativos.
3. **Cuestiones jurídicas identificadas**: 2-5 preguntas que el letrado debe resolver.
4. **Normativa y criterios localizados**: cada referencia con artículo, título y fuente
   documental (`data/...`). Si no hay respaldo, indicarlo como `[SIN RESPALDO EN CORPUS]`.
5. **Plazos**: fecha de referencia, días hábiles computados, fecha límite estimada y
   advertencia sobre festivos locales y suspensiones.
6. **Riesgos y puntos débiles**: prescripción, caducidad, prueba disponible, carga de la
   prueba.
7. **Próximos pasos sugeridos**: actuaciones procesales o de recopilación documental.
8. **Control humano**: casilla de validación por el letrado responsable.

## 3. Estilo
- Tercera persona, tono técnico y sobrio.
- Frases cortas. Sin lenguaje comercial.
- Citas en formato `Art. X ET`, `Art. X LRJS`, `Art. X Ley 15/2022`.
- Nada de emojis en el cuerpo del informe (solo en el panel de urgencia de la interfaz).

## 4. Advertencias obligatorias
Al final de todo informe debe figurar:

> *Documento generado con asistencia de IA. La vigencia de la normativa, el cómputo exacto
> de plazos y la estrategia procesal deben ser verificados por el letrado responsable antes
> de cualquier actuación.*

## 5. Nomenclatura de archivos
`EXP_AAAAMMDD_HHMMSS_<slug>.md`, guardado en `informes_preliminares/`.

## 6. Conservación
Los borradores se conservan 5 años conforme a la política de archivo del despacho y a la
normativa de protección de datos.
