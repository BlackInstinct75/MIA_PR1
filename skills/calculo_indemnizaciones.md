# Skill: calculo_indemnizaciones

## Cuándo aplicarla
Cuando el caso requiera cuantificar una indemnización o una reclamación económica.

## Reglas
1. **Despido improcedente** (art. 56.1 ET): 33 días de salario por año de servicio, con
   prorrateo por meses de los periodos inferiores al año y límite de 24 mensualidades.
2. **Contratos anteriores al 12/02/2012** (DT 11.ª ET): 45 días por año hasta el
   11/02/2012 y 33 días por año desde el 12/02/2012, con tope global de 720 días salvo que
   el tramo anterior supere esa cifra, en cuyo caso se aplica el importe del tramo anterior
   con el límite de 42 mensualidades.
3. **Despido objetivo** (art. 53.1.b ET): 20 días por año de servicio, límite 12
   mensualidades.
4. **Despido colectivo** (art. 51 ET): 20 días por año, límite 12 mensualidades.
5. **Salarios de tramitación**: se abonan desde la fecha del despido hasta la notificación
   de la sentencia (o hasta el nuevo empleo), solo si se declara nulidad o si el empresario
   opta por la readmisión en el despido improcedente.

## Cómo usar la herramienta
Llama a `calcular_indemnizacion_despido` con:
- `fecha_alta_iso` y `fecha_baja_iso` (formato `YYYY-MM-DD`),
- `salario_bruto_anual` (salario anual bruto incluida prorrata de pagas extra),
- `dias_por_anio` (33 para improcedente, 20 para objetivo/colectivo),
- `limite_mensualidades` (24 o 12).

## Presentación del resultado
Muestra siempre:
- días de salario reconocidos,
- salario diario utilizado,
- importe bruto resultante,
- norma aplicada,
- y la advertencia de que el cálculo es **orientativo** y debe revisarse.

## Errores que debes evitar
- Confundir salario mensual con salario anual.
- Olvidar la prorrata de pagas extraordinarias.
- Aplicar 45 días a toda la antigüedad en contratos posteriores a 2012.
- Presentar el importe como definitivo.
