# Skill: redaccion_informe

## Cuándo aplicarla
Al generar el borrador que se guardará en `informes_preliminares/`.

## Estructura obligatoria (protocolo PT-02)
```markdown
# Informe preliminar — <expediente o referencia>

**Área:** <rama>
**Urgencia:** <ALTA|MEDIA|BAJA>
**Fecha de generación:** <ISO>

## 1. Resumen de hechos
<relato neutro y cronológico>

## 2. Cuestiones jurídicas identificadas
1. ...

## 3. Normativa y criterios localizados
- **Art. X ET** — <cita breve>. *Fuente:* `data/...`
- [SIN RESPALDO EN CORPUS] si no hay documento que lo sostenga.

## 4. Plazos
| Hito | Fecha | Cómputo |
|---|---|---|
| Hecho | ... | día 0 |
| Caducidad | ... | 20 días hábiles |

## 5. Riesgos y puntos débiles
- ...

## 6. Próximos pasos
1. ...

## 7. Control humano
- [ ] Validado por letrado responsable: ______________
- Fecha de validación: __________

---
*Documento generado con asistencia de IA. La vigencia de la normativa, el cómputo exacto de
plazos y la estrategia procesal deben ser verificados por el letrado responsable antes de
cualquier actuación.*
```

## Regla de plazos (crítica)
La tabla de caducidad **solo** se rellena cuando el caso sea un **despido o extinción**
(20 días hábiles). En reclamaciones de cantidad, jornada, permisos o cualquier otra materia,
escribe en su lugar:

> *Sin plazo de caducidad. Prescripción de la reclamación de cantidad: 1 año (art. 59.1 ET).*

Nunca inventes una fecha de caducidad si no hay despido. Si dudas, deja "plazo a confirmar
por el letrado".

## Regla de cuantificación
Si el caso implica una cantidad económica (horas extra, indemnización, salarios), el informe
debe incluir el **importe y su desglose** calculados con la herramienta correspondiente.

## Reglas de redacción
1. **Nunca** cites un artículo que no aparezca en el resultado de
   `buscar_normativa_y_criterios`.
2. Si la búsqueda no devuelve nada útil, escribe `[SIN RESPALDO EN CORPUS]` y explica qué
   documentación falta.
3. No uses primera persona ni lenguaje comercial.
4. No incluyas datos personales identificativos; usa roles (`trabajador A`, `empresa B`).
5. Cierra siempre con la advertencia de revisión humana.
