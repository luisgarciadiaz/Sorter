# Changelog

## [0.6] - 2026-04-03
### Added
- **Clasificación Universal:** Ahora soporta cualquier tipo de archivo (EPUB, DOCX, TXT) mediante fallback por nombre.
- **Resiliencia en PDF:** Si un PDF es ileíble, se clasifica automáticamente por nombre de archivo.

## [0.5] - 2026-04-03

### Added

- **Persistencia SQL:** Implementación de SQLite para guardar el mapeo de autores a categorías.
- **Optimización de Velocidad:** El script ahora consulta la base de datos antes de llamar a la IA.
- **Cierre Elegante:** Se añadió el cierre de la conexión a la DB al finalizar el proceso.

## [0.2] - 2026-04-03

### Fixed

- Mejoras en el filtrado de autores ignorados (admin, unknown, etc.).
- Debug logs mejorados para el proceso de clasificación.
