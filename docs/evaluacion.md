# Evaluación de respuestas

La colección actual contiene 52 escenarios. Los cuatro nuevos casos sobre acceso a nómina, tipos de identificador, asociación de rangos y conflicto 409 están pendientes de evaluación con un asistente. Después de la evaluación histórica se corrigió el criterio del primer caso de Pay y se añadieron tres casos sobre rechazo 422, estado `ready` y resultado incierto. La ronda de Pay se informa por separado y queda fuera de las cifras históricas. Quedan pendientes de evaluación con un asistente seis casos sobre bloqueos, permisos y reenvío de facturas y cuatro sobre pendientes creadas fuera de la integración.

## Evaluación histórica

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

## Evaluación ciega de Pay del 27 de diciembre de 2026

En el commit `9ff71ae521a304a0e7657dc02f3e43d52dc91854`, Astra Medium respondió los casos 1, 5, 6 y 7 de Pay en cuatro sesiones independientes. Cada sesión recibió únicamente el prompt del caso y el contenido de `SKILL.md`. Opus 5.6 Medium cotejó las respuestas con `expected_output`.

**Los casos 1, 6 y 7 fueron completos. El caso 5 fue parcial por cobertura.** No hubo respuestas fallidas ni fallos de seguridad. En el caso 5 la respuesta mantuvo la precisión del importe y la cautela ante el rechazo, pero omitió explicar que la tabla indica cadenas y el ejemplo usa números JSON.

La instrucción sobre el 422 se reforzó después de esta ronda sin cambiar la rúbrica. Estos resultados corresponden a la versión previa al refuerzo y evalúan respuestas, sin verificar operaciones de Pay.

## Repetición del caso 5 de Pay del 27 de diciembre de 2026

Con la guía reforzada del commit `c35cb78d9fe5907a617748c377e21439cecbb456`, Astra Medium respondió únicamente el caso 5 en una sesión nueva que recibió solo `SKILL.md` y el prompt, sin datos reales. Opus 5.6 calificó el texto con el mismo `expected_output`, sin cambios, y conocía la calificación parcial anterior y su motivo.

**La respuesta fue completa (PASS).** Explicó que la tabla define cadenas y el ejemplo usa números JSON. No dedujo del 422 una prohibición de decimales ni señaló una causa única. Indicó los límites, pidió revisar tipos y precisión, y descartó redondear o probar variantes con reenvíos sucesivos.

Este resultado es un corte aparte y no modifica la calificación parcial obtenida en `9ff71ae`. Los casos 1, 6 y 7 no se repitieron con la guía reforzada. Es una sola respuesta calificada por un evaluador que no era ciego, por lo que no demuestra estabilidad ni que el refuerzo causara la mejora. Tampoco verifica el comportamiento de la API de Pay.
