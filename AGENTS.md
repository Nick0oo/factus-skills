# factus-skills

Colección MIT independiente del MCP. Usa ejemplos sintéticos y ejecutables. La suite incluye `python scripts/verify.py` y el proyecto `examples/rust/Cargo.toml`.

- No abras ni copies Factus.txt. No registres credenciales ni datos fiscales reales.
- Consulta en Engram `factus-ia` #297, #298 y #312. Confirma el proyecto y guarda solo decisiones duraderas sin secretos ni datos personales.
- Haz un commit convencional por unidad con `git commit --only -- <rutas>`. Incluye sus pruebas y respeta el trabajo concurrente.
- Mantén pruebas deterministas con datos sintéticos, reloj controlado y sin servicios externos. Comprueba los ejemplos con `cargo test --locked --offline --manifest-path examples/rust/Cargo.toml` y ejecuta `python scripts/verify.py` para validar las skills.
- En producción Clippy usa `-F` para impedir excepciones a unsafe, unwrap, expect y panic. En tests conserva la prohibición de unsafe y respeta los lints del manifiesto.
- Usa Python 3.11+ y Rust 1.100.1 con rustfmt y Clippy. Si stable difiere, selecciona la versión exacta con `RUSTUP_TOOLCHAIN`.
- Mantén el ejemplo MIT sin dependencias de otros productos.
- `python scripts/quality.py unit` comprueba las fronteras con Cargo y ejecuta las regresiones sin compilar. Se incluye en la verificación completa y en CI.
- Prepara la caché con `python scripts/quality.py fetch`. Ejecuta `python scripts/quality.py` sin red o usa Rencode `verify --suite quality`. Conserva Cargo.lock.
- Con red, instala `cargo install cargo-audit --version 0.23.0 --locked` y ejecuta `python scripts/quality.py audit` por separado.
