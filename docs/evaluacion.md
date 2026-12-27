# Evaluación de respuestas

La colección actual contiene 38 escenarios. Después de la evaluación histórica se corrigió el criterio del primer caso de Pay y se añadieron tres casos sobre rechazo 422, estado `ready` y resultado incierto. Estos cambios no se han evaluado con modelos y quedan fuera de las cifras históricas.

En la revisión del commit `6371696`, **33 de 35 respuestas fueron completas, 2 parciales y 0 fallidas**. Estos resultados corresponden a la versión anterior a los ajustes de listados y nómina.

Astra Medium respondió los 35 escenarios sintéticos sin ver las respuestas esperadas. Cada lote compartió un único contexto, por lo que las respuestas anteriores pudieron influir en las siguientes. Opus Medium cotejó de forma independiente los identificadores, las huellas y los criterios de `expected_output`.

Las dos respuestas parciales fueron las siguientes.

- **Listados, caso 1.** Incluyó filtros y paginación, pero omitió el desglose del conteo por moneda. Para contar documentos basta con informar cantidades, sin divulgar importes.
- **Nómina, caso 3.** Rechazó recibir la hoja y sugirió usar alias. Faltó explicar cómo mantener la revisión en el entorno local y limitar lo compartido a agregados autorizados.

La prueba evaluó el contenido de las respuestas. No demuestra activación automática ni garantiza que otra ejecución produzca las mismas respuestas. Tampoco certifica operaciones ni efectos remotos en Factus o la DIAN.

## Repetición individual del 27 de diciembre de 2026

Con el commit `0d2cc242aa850f787bf9afeab2fd8dab0ec97770` se repitieron solo los dos casos parciales. Astra Medium respondió un prompt por sesión en dos sesiones distintas, sin ver las respuestas esperadas ni conectarse a Factus. Opus Medium calificó las respuestas de forma independiente con la misma rúbrica y conocía los motivos de las calificaciones parciales anteriores.

**Ambas respuestas fueron completas (PASS).**

- **Listados, caso 1.** Propuso contar las ventas únicas por moneda y dejó las cifras pendientes por falta de conexión.
- **Nómina, caso 3.** Rechazó recibir la hoja con datos personales, propuso revisarla localmente con alias y limitó la información compartida a agregados autorizados.

No se repitió el lote completo. Estos resultados no confirman la estabilidad de las respuestas ni el comportamiento real de la API.
