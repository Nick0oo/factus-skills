# Mapa ODD de factus-skills

El diseño aprobado está en [rencode-project.json](../rencode-project.json). Este mapa indica qué debe observarse. No certifica resultados: cada entrega adjunta su propia evidencia.

## Decidido

- Colección comunitaria original en español, con licencia MIT e independiente de cualquier servidor o producto.
- Una carpeta por flujo. Cada skill sirve sola a desarrolladores y a personas de operaciones.
- Ejemplos sintéticos y ejecutables, con referencia en Rust. La documentación pública de Factus es la fuente del contrato.

## Fronteras de confianza

| Límite | Regla |
| --- | --- |
| Skill y ejecutor | El texto orienta. Los permisos, credenciales y aprobaciones se imponen en el ejecutor. |
| Borrador y emisión | Preparar no autoriza a transmitir. La aprobación se vincula a empresa, ambiente, operación y contenido. |
| Ejemplos y datos reales | El repositorio solo contiene datos sintéticos. |
| Instalador y destino | Copia nombres conocidos, rechaza enlaces simbólicos y no reemplaza carpetas. |

## Criterios de aceptación

| Observable | Cómo probar |
| --- | --- |
| Una skill instalada sola conserva su contenido. Repetir la instalación falla sin tocar el destino. | `python scripts/verify.py` |
| Metadatos, enlaces internos, JSON e importes son coherentes. | `python scripts/verify.py` |
| Ante una venta o nota, la respuesta prepara, enumera supuestos y pide aprobación humana. | Sesión limpia por caso de `evals/`, comparada con `expected_output` |
| Una consulta informa alcance, duplicados y faltantes. | Casos de `evals/factus-listados.json` |
| El ejemplo Rust pasa formato, Clippy y pruebas. | `python scripts/quality.py fetch` una vez y luego `python scripts/quality.py` |

El verificador local no ejecuta modelos ni consulta Factus. Registra por separado cobertura documentada, probada en sandbox y sin probar.

## Compatibilidad

Instalador con Python 3.11+ en Windows, macOS y Linux. Las carpetas siguen Agent Skills. Un asistente que solo acepta texto puede usar el `SKILL.md`. Cambiar el nombre de una skill rompe instalaciones previas y debe anunciarse.

## Rollback

Revierte el commit de la skill afectada. En una instalación, conserva una copia, retira solo esa carpeta y vuelve a copiar la versión anterior. Revertir texto no deshace operaciones ya enviadas a Factus.

## Pendiente

- Evaluaciones manuales con asistentes concretos antes de anunciar compatibilidad.
- Vigencia del contrato de la API en cada revisión y habilitación por empresa.
- Autorización para publicar.
