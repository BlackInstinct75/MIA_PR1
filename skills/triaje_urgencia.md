# Skill: triaje_urgencia

## Cuándo aplicarla
Siempre, antes de redactar cualquier informe. Su objetivo es fijar el nivel de urgencia y
detectar si el caso debe escalarse a un letrado de forma inmediata.

## Procedimiento
1. Extrae del relato: **tipo de conflicto**, **fecha del hecho**, **fecha de notificación**
   y **antigüedad**.
2. Si el conflicto es un despido o extinción:
   - Identifica la modalidad (disciplinario, objetivo, colectivo).
   - Comprueba si la comunicación fue por escrito y con expresión de causa.
   - Calcula el plazo de caducidad de **20 días hábiles** desde el día siguiente a los
     efectos.
   - Si el plazo vence en **10 días hábiles o menos**, urgencia **ALTA**.
3. Si hay baja médica, embarazo, discapacidad, permiso o solicitud de conciliación
   relacionados con la decisión empresarial, marca **indicio de discriminación** y urgencia
   **ALTA**.
4. Si es reclamación de cantidad sin plazo perentorio, urgencia **MEDIA**.
5. Si es consulta informativa o de prevención, urgencia **BAJA**.

## Umbrales
| Situación | Urgencia |
|---|---|
| Plazo de caducidad ≤ 10 días hábiles | Alta |
| Despido notificado hace ≤ 7 días naturales | Alta |
| Indicios de discriminación o represalia | Alta |
| Modificación de jornada o condiciones denegada | Media |
| Reclamación de cantidad o vacaciones | Media |
| Consulta informativa | Baja |

## Salida esperada
Un bloque de 4 líneas con: modalidad detectada, fecha de referencia, plazo estimado y
nivel de urgencia con su motivo. No redactes el informe todavía.

## Errores que debes evitar
- Contar días naturales en lugar de hábiles.
- Olvidar que agosto **sí** cuenta en despido (art. 43.4 LRJS).
- Dar por hecho que un despido verbal tiene efectos distintos: un despido verbal es
  formalmente improcedente, pero el plazo de caducidad corre igualmente.
