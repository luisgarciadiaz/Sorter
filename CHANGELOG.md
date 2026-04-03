# Changelog

## [0.9] - 2026-04-03
### Added
- **Soporte Nativo de EPUB:** Extracción automática de metadatos (Autor y Título) desde el archivo `content.opf` interno.
- **Flujo de Persistencia EPUB:** Los autores detectados en EPUBs se guardan en la base de datos SQL para futuras clasificaciones.

## [0.8] - 2026-04-03
### Added
- **Regla Crítica de Multimedia:** Gemma ahora tiene la instrucción estricta de clasificar Audio/Video siempre como Categoría 04.
- **Claridad de Prompt:** Se ha mejorado la estructura del mensaje enviado a la IA.

## [0.7] - 2026-04-03
### Added
- **Filtro de Autores Mejorado:** Se banean nombres genéricos como "default", "nombre", "usuario", "nombre.usuario".
- **Mejoras de Unicode:** Robustez mejorada para logs con caracteres especiales.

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
