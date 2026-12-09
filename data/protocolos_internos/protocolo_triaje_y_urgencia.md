# Protocolo interno PT-01 — Triaje y clasificación de urgencia

> Documento interno de PORTAM & Asociados Abogados. Uso exclusivo del despacho.

## 1. Objeto
Definir cómo el asistente clasifica una consulta entrante antes de que un abogado la
revise, y cuándo debe interrumpirse el flujo automático.

## 2. Ámbito de cobertura
- **Cubierto**: Derecho Laboral conforme al corpus indexado (despido, extinción,
  modificación de condiciones, jornada, salario, incapacidad temporal).
- **No cubierto**: Civil, Arrendamientos, Penal, Mercantil, Familia, Extranjería,
  Administrativo. Si la consulta es claramente de otra rama, el agente **no debe generar
  informe** y debe devolver una respuesta de derivación.

## 3. Niveles de urgencia
| Nivel | Criterio | Actuación |
|---|---|---|
| **Alta** | Despido notificado en los últimos 7 días, plazo de caducidad en curso, sanción o extinción con efectos inmediatos, despido de persona en baja médica o embarazada | Aviso destacado, cómputo de plazo en el mismo informe y recomendación de presentar papeleta de conciliación de inmediato |
| **Media** | Conflicto laboral sin plazo perentorio inmediato (impago de nómina, modificación de jornada, denegación de permisos) | Informe ordinario con plazos orientativos |
| **Baja** | Consulta informativa, prevención o documentación | Informe ordinario sin alerta |

## 4. Regla de escalado obligatorio a persona
El agente **nunca** decide por sí mismo. Escala siempre cuando:
1. Existe plazo de caducidad de 20 días hábiles en curso (despido).
2. Aparecen indicios de discriminación (enfermedad, embarazo, sexo, edad, discapacidad,
   represalia por solicitar conciliación).
3. El caso exige interpretar un **convenio colectivo** no indexado.
4. Hay riesgo de sanción al trabajador o de despido disciplinario ya ejecutado.
5. La documentación aportada es insuficiente para calificar los hechos.

## 5. Prohibiciones
- No emitir juicios de valor sobre la estrategia procesal.
- No prometer resultados ni cuantías indemnizatorias definitivas.
- No citar artículos que no aparezcan en el resultado de la búsqueda documental.

## 6. Registro
Toda consulta genera: resumen de triaje, nivel de urgencia, borrador de informe en
`informes_preliminares/` y traza en Langfuse para auditoría interna.
