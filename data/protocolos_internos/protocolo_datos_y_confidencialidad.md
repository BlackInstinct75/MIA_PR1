# Protocolo interno PT-04 — Datos personales, confidencialidad y uso de IA

> Documento interno de PORTAM & Asociados Abogados.

## 1. Principio
El asistente es una herramienta **interna de apoyo**. No se usa para comunicarse
directamente con clientes ni con terceros.

## 2. Datos que no deben introducirse
- Nombre y apellidos reales, DNI, NIE, número de afiliación, IBAN, dirección completa.
- Datos de salud identificativos (diagnósticos concretos, informes médicos completos).
- Datos de menores.
- Cualquier dato incluido en un procedimiento bajo secreto.

Se sustituirán por **iniciales, roles y referencias internas** (`trabajador A`, `empresa B`,
`expediente 2026/0142`).

## 3. Base jurídica y encargados del tratamiento
- La herramienta se apoya en un proveedor de modelos de lenguaje (OpenRouter) y en una
  plataforma de observabilidad (Langfuse).
- Antes de usar el asistente con datos reales, el despacho debe formalizar el contrato de
  encargado del tratamiento (art. 28 RGPD) con cada proveedor y verificar la región de
  tratamiento.
- Las trazas de Langfuse pueden contener el texto de la consulta: se configuran con
  retención limitada y acceso restringido al equipo.

## 4. Minimización
El agente recibe únicamente los hechos necesarios para el triaje. No se envían expedientes
completos ni documentos escaneados.

## 5. Trazabilidad
Cada ejecución queda registrada en Langfuse con identificador de sesión, área jurídica,
nivel de urgencia y herramientas invocadas. El registro se conserva para auditoría interna
y control de calidad.

## 6. Supervisión humana
Ninguna salida del asistente tiene efectos jurídicos sin la validación expresa de un
letrado. El informe preliminar incorpora siempre la advertencia de revisión profesional.
