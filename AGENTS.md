# factus-skills

Colección MIT independiente del MCP. Usa ejemplos sintéticos y ejecutables. La suite incluye `python scripts/verify.py` y el proyecto `examples/rust/Cargo.toml`.

- No abras ni copies Factus.txt. No registres credenciales ni datos fiscales reales.
- Haz commits convencionales por unidad y limita cada commit a sus rutas.
- Usa Python 3.11+ y Rust 1.100.1 con rustfmt y Clippy. Si stable difiere, selecciona la versión exacta con `RUSTUP_TOOLCHAIN`.
- Prepara la caché con `python scripts/quality.py fetch`. Ejecuta `python scripts/quality.py` sin red o usa Rencode `verify --suite quality`. Conserva Cargo.lock.
- Con red, instala `cargo install cargo-audit --version 0.23.0 --locked` y ejecuta `python scripts/quality.py audit` por separado.
