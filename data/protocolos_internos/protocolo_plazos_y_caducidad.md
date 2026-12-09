# Protocolo interno PT-03 — Cómputo de plazos y caducidad

> Documento interno de PORTAM & Asociados Abogados.

## 1. Regla general
Los plazos de **caducidad** no se interrumpen, solo se **suspenden** por la presentación de
la papeleta de conciliación (art. 65.1 LRJS). Los de **prescripción** se interrumpen por
reclamación extrajudicial.

## 2. Plazos de referencia
| Acción | Plazo | Norma |
|---|---|---|
| Impugnar despido (disciplinario u objetivo) | **20 días hábiles** desde el día siguiente a los efectos | Art. 59.3 ET / Art. 103.1 LRJS |
| Reclamación de cantidad | **1 año** desde que la cantidad fue exigible | Art. 59.1 ET |
| Prescripción de faltas del trabajador | 60 días desde el conocimiento / 6 meses desde la comisión | Art. 59.2 ET |
| Recurso de suplicación | 5 días hábiles desde la notificación | Art. 191 y ss. LRJS |
| Reclamación previa Seguridad Social | 30 días | Art. 71 LRJS |

## 3. Cómputo de días hábiles
1. Se excluyen **sábados, domingos y festivos** nacionales, autonómicos y locales.
2. Se excluyen el 24 y el 31 de diciembre.
3. **Agosto**: inhábil con carácter general, **pero hábil para despido, extinción,
   movilidad geográfica, modificación sustancial, conciliación y tutela de derechos
   fundamentales** (art. 43.4 LRJS). En despido, agosto **cuenta**.
4. El día del despido **no** se computa; se empieza a contar al día siguiente.
5. El plazo vence el último día hábil a las 23:59 (presentación telemática) o al cierre del
   registro presencial.

## 4. Festivos
El sistema incorpora los **festivos nacionales** en `data/festivos/festivos_nacionales.json`
y deduce los que caen en sábado o domingo. Los festivos **autonómicos y locales** deben
añadirse manualmente en cada expediente: el cálculo automático es una estimación y debe
revisarse antes de presentar cualquier escrito.

## 5. Suspensión por conciliación
- Papeleta presentada el día D → el cómputo se suspende.
- Se reanuda al día siguiente del acto de conciliación, o a los 15 días de la presentación
  si no se celebra.
- La papeleta debe presentarse **antes** de que venza el plazo de 20 días.

## 6. Cautelas
- No confundir días **naturales** con **hábiles**.
- No aplicar el cómputo administrativo (Ley 39/2015) a plazos procesales.
- En despido nulo por discriminación, el plazo sigue siendo de 20 días hábiles: la
  caducidad no se amplía por la naturaleza del derecho afectado.
