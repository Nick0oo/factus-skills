# Factus Skills

Colección comunitaria original en español, con [licencia MIT](LICENSE). Los avisos de copyright corresponden a Ren Tech y a los colaboradores de factus-skills. Es independiente de Factus y de la DIAN. No requiere MCP, SDK, cuenta ni un lenguaje concreto para preparar consultas, revisar contratos o trabajar con ejemplos sintéticos.

## Instalar las 11 skills

Con Git y Python 3.11+ en Windows, macOS o Linux, abre una terminal en la carpeta que contiene tu proyecto. El ejemplo supone que el proyecto se llama `tienda`. Si ya tienes el repositorio, entra directamente en su raíz.

```sh
git clone https://github.com/Nick0oo/factus-skills.git
cd factus-skills
```

Sustituye `../tienda` por la ruta de tu proyecto en la comprobación y en el comando de instalación. Comprueba primero que la ruta absoluta impresa corresponde a tu proyecto.

```sh
python -c "from pathlib import Path; print(Path('../tienda').resolve(strict=True))"
```

Si la comprobación falla o la ruta no coincide, corrígela antes de seguir. El instalador crea las carpetas que faltan, incluso si escribiste mal el nombre del proyecto. Puede convivir con otras skills si sus nombres no coinciden. Elige **un** comando para tu cliente.

**[Codex](https://developers.openai.com/codex/skills/)**

```sh
python scripts/install.py ../tienda/.agents/skills --all
```

**[Claude Code](https://code.claude.com/docs/en/skills)**

```sh
python scripts/install.py ../tienda/.claude/skills --all
```

### Ampliar una instalación parcial

Si ya instalaste `factus-acceso`, `factus-listados` y `factus-notas` en Codex, añade ventas y diagnóstico por nombre.

```sh
python scripts/install.py ../tienda/.agents/skills factus-ventas factus-diagnostico
```

Para Claude Code cambia el destino a `../tienda/.claude/skills`. Incluye solo los nombres que falten. Si alguna carpeta solicitada ya existe, el instalador se detiene antes de copiar y conserva tus archivos. Por eso `--all` no completa una instalación parcial.

Si Python se llama `py -3` o `python3` en tu sistema, usa ese comando. Elige una ruta de destino sin enlaces simbólicos ni uniones. El instalador no sustituye carpetas existentes. Revisa cualquier versión previa y guarda una copia antes de actualizar. Para desinstalar, retira únicamente las carpetas que instalaste. Abre una sesión nueva y menciona la skill por nombre.

Cada subcarpeta de `skills/` funciona por separado. Copia la carpeta completa a la raíz de skills del cliente compatible con [Agent Skills](https://agentskills.io/specification). Para redistribuir, incluye la licencia. Si tu asistente solo admite texto, adjunta el `SKILL.md` elegido y pide seguir sus instrucciones. No incluyas secretos.

### Comprobar el descubrimiento en Claude Code

Desde la raíz del repositorio, entra en el proyecto donde instalaste las guías y abre Claude Code en la terminal local.

```sh
cd ../tienda
claude
```

En esa sesión ejecuta `/skills` y busca `factus-ventas` y `factus-notas`. Prueba `/factus-notas Sin red ni envíos, comprueba el ajuste sintético de FV7`. Espera una reducción de 3570.00 COP. Si no aparece, comprueba que estés en el proyecto correcto y que exista `.claude/skills/factus-notas/SKILL.md`. Consulta la [guía oficial de Claude Code](https://code.claude.com/docs/en/skills). Este procedimiento está documentado y queda pendiente verificarlo en una sesión nueva de Claude Code.

## Elegir el flujo

| Skill | Prueba de entrada |
| --- | --- |
| [Conectar una empresa](skills/factus-acceso/SKILL.md) | ¿Cómo renuevo una sesión de Factus sin mostrar claves? |
| [Consultar ventas](skills/factus-listados/SKILL.md) | Cuenta las ventas validadas creadas en abril de 2026. |
| [Preparar una factura electrónica](skills/factus-ventas/SKILL.md) | Prepara sin emitir dos unidades de 8000 con IVA supuesto del 19 %. |
| [Ajustar una venta](skills/factus-notas/SKILL.md) | Nos devolvieron una unidad de FV7. ¿Cómo ajusto la venta? |
| [Migrar y diagnosticar](skills/factus-diagnostico/SKILL.md) | Al migrar 11900 con IVA incluido del 19 % me cambió el total. |
| [Descargar XML individual o por lotes](skills/factus-descargas/SKILL.md) | Tengo tres CUFE, dos iguales, y el otro ya descargado. ¿Cuántas consultas faltan? |
| [Revisar recepciones y RADIAN](skills/factus-radian/SKILL.md) | Lista las recepciones con eventos pendientes de mi proveedor. |
| [Emitir o ajustar documentos soporte](skills/factus-soporte/SKILL.md) | Prepara un soporte semanal por dos servicios de días anteriores. |
| [Revisar nómina electrónica](skills/factus-nomina/SKILL.md) | Revisa una nómina sintética con devengos 1500, deducciones 200 y neto 1299. |
| [Revisar rangos de numeración](skills/factus-rangos/SKILL.md) | El rango va de 1 a 100 y current es 100. ¿Cuántos quedan? |
| [Crear y conciliar recaudos Pay](skills/factus-pay/SKILL.md) | Prepara un QR de 19040 COP que expire en 20 minutos. |

## Primer ejercicio

> Usa factus-listados. Sin red, prepara la consulta de ventas validadas creadas en abril de 2026. Recibí dos páginas con números A1, A2 y luego A2, A3 con idénticos importes por número. ¿Qué reportarías?

Espera una consulta GET con fechas de creación y estado 1, tres ventas únicas y un duplicado. Pide el total de control para evaluar la cobertura. Un diseño de integración puede incluir código en el lenguaje del usuario. Para una persona de operaciones prioriza alcance, faltantes, riesgo y próxima decisión.

En Codex, abre una sesión en `tienda` y pide «Usa $factus-notas. Sin red ni envíos, abre el ejemplo de crédito con referencia y comprueba el ajuste de FV7». Debe encontrar el [JSON completo](skills/factus-notas/references/credito-con-referencia.json) y calcular una reducción de 3570.00 COP. Si solo puedes adjuntar texto, incluye también el JSON. Si falta el ejemplo, comprueba que `references/` esté junto a `SKILL.md` dentro de `factus-notas/`.

## Comprobar una factura sin red

Para la [venta a crédito](skills/factus-ventas/references/venta-credito.json), ejecuta `python skills/factus-ventas/scripts/validar.py --credito-desde 2026-12-27` desde el repositorio. A 30 días calendario vence el 2027-01-26 por 19040.00 COP. Solo se comprueba el borrador, sin correo ni emisión.

Desde la raíz del repositorio, con Python 3.11+ y sin instalar dependencias, revisa la [venta sintética](skills/factus-ventas/references/venta.json) y reproduce [los casos de diagnóstico](skills/factus-diagnostico/SKILL.md).

```sh
python skills/factus-ventas/scripts/validar.py
python skills/factus-diagnostico/scripts/conciliar.py
```

Prueba también `python skills/factus-diagnostico/scripts/conciliar.py timeout ausente`, `500 incierta` o `503 identica` como alternativas de estado y caso. Una respuesta perdida no demuestra que falte la factura. El simulador describe la decisión sin enviar solicitudes.

Espera una base de 16000.00 COP, IVA de 3040.00 y total de 19040.00. El precio neto fijo es 8000.00 por unidad. El segundo comando muestra todos los casos. Añade `409 identica` para practicar la recuperación de una factura propia validada o `409 ausente` para investigar un bloqueo sin coincidencia propia. Ambos programas funcionan también desde las carpetas instaladas. Consulta la [guía de preparación](skills/factus-ventas/SKILL.md) para probar una copia con un pago incorrecto.

## Trabajar con datos reales

- Comienza en local. El [sandbox público](https://developers.factus.com.co/buenas-practicas/preguntas-frecuentes/) es compartido. Usa identidades ficticias. No introduzcas claves ni documentos reales en el chat.
- Para ejecutar, proporciona un cliente HTTP de confianza con acceso limitado por NIT, ambiente y rol. Almacena credenciales fuera del repositorio. Bloquea redirecciones de autenticación, oculta parámetros sensibles y separa sesiones.
- La aprobación de un borrador no autoriza su transmisión. Vincula la autorización al operador, NIT, entorno, operación, referencia, contenido, importe, destinatario y vigencia. Invalídala si algo cambia. Aplica el control en el ejecutor, pues el texto de una skill no impone permisos técnicos.
- Protege originales y comprobantes con cifrado, acceso mínimo y retención acordada. Pide al responsable confirmar criterios tributarios. Documenta la fuente, el estado observado y lo que falta por verificar.

## Revisar la colección

Consulta los [resultados y límites de la evaluación de 35 respuestas](docs/evaluacion.md).

Contratos revisados el 27 de diciembre de 2026 con el [índice de Factus](https://developers.factus.com.co/llms.txt), [rutas v2](https://developers.factus.com.co/endpoints), [Factus Pay](https://pay-developers.factus.com.co/) y páginas específicas enlazadas en cada flujo. Confirma la vigencia y la habilitación por empresa antes de integrar.

Ejecuta `python scripts/verify.py` desde el repositorio. La verificación local comprueba metadatos, enlaces internos, formato de fuentes, instalación y ejemplos sin conectarse a Factus. Los archivos de `evals/` contienen escenarios sintéticos y criterios de revisión. Para una evaluación manual abre una sesión limpia por caso, proporciona solo la skill y el prompt, registra la respuesta y compárala con `expected_output`. Separa fallos de activación, contrato, seguridad y cobertura. El verificador no ejecuta modelos ni certifica respuestas remotas.

| Alcance | Evidencia local | Validación pendiente |
| --- | --- | --- |
| 11 flujos | Instalación individual y conjunta, metadatos, enlaces locales y plantillas HTTP | Activación y calidad de las respuestas en cada asistente |
| Factus v2 | Filtros de ventas, cálculo de la factura, reintento simulado y planificación de lotes | Respuestas autenticadas, validación DIAN y descarga de XML |
| Pay | Importe, límites y cuerpo de creación sintético | Autenticación, cobro y entrega de avisos en sandbox |

## Simular en Rust estable

El [proyecto de ejemplo](examples/rust/Cargo.toml) usa solo la biblioteca estándar. Compílalo desde esta copia completa, pues incluye el [JSON de venta](skills/factus-ventas/references/venta.json). El [programa](examples/rust/src/main.rs) simula un primer timeout y varios resultados de la búsqueda. No abre conexiones, no lee credenciales ni concede permisos reales.

```sh
cargo run --locked --offline --manifest-path examples/rust/Cargo.toml
cargo run --locked --offline --manifest-path examples/rust/Cargo.toml -- ausente
cargo run --locked --offline --manifest-path examples/rust/Cargo.toml -- existente
cargo run --locked --offline --manifest-path examples/rust/Cargo.toml -- timeout
cargo test --locked --offline --manifest-path examples/rust/Cargo.toml
```

Sin argumentos solo se produce un borrador. Con `ausente` se simula autorización para repetir el POST después del GET, con la referencia y el cuerpo originales. Con `existente` se recupera la emisión previa. Con `timeout` se detiene tras el segundo intento. Prueba también `incierta`, `diferente` y `pendiente`. En una integración real, conserva solicitud y autorización de forma duradera, compara el documento recuperado y bloquea ejecuciones simultáneas por NIT y referencia.

### Construir el cuerpo de un recaudo

```sh
cargo run --locked --offline --manifest-path examples/rust/Cargo.toml -- pay 19040.00
```

El [validador](examples/rust/src/pay.rs) calcula en centésimas y genera un borrador con dos enteros JSON para pesos enteros y segundos. Conserva las fracciones exactas como números JSON locales. Confirma su aceptación antes de transmitir, dada la diferencia entre la tabla y el [ejemplo oficial](https://pay-developers.factus.com.co/recaudos/crear/). Rechaza montos fuera de rango y precisiones superiores a dos decimales.

La simulación no crea QR ni inicia sesión. Autenticar en Pay invalida el token anterior del usuario de inmediato. Coordina la rotación con el titular. Un HTTP 200 no confirma por sí solo pago ni duplicado. Si queda alguna duda, consulta el detalle por referencia sin reenviar.
