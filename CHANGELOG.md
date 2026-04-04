# Changelog

## [0.16] - 2026-04-04
### Added
- **Periodo de Enfriamiento (10 días):** Nueva tabla `intentos_fallidos` para registrar archivos que no pudieron ser clasificados.
- **Ignorado Temporal:** Los archivos que fallen en una ejecución serán ignorados automáticamente durante los siguientes 10 días para evitar el consumo innecesario de recursos.
- **Gestión Automática de Fallos:** Los registros se limpian automáticamente si un archivo es movido con éxito (por ejemplo, si el usuario corrigió el contenido).

## [0.15] - 2026-04-04
### Added
- **Optimización de Escaneo:** Nueva tabla `sesiones` en la base de datos para registrar el número de archivos por carpeta.
- **Detección de Cambios en Raíz:** El script ahora termina inmediatamente si el número total de archivos en `Unsorted` no ha cambiado desde la última ejecución exitosa.
- **Persistencia de Sesión:** El estado se guarda al finalizar la tarea para evitar re-escaneos innecesarios.

## [0.14] - 2026-04-04
### Added
- **Pre-escaneo de Archivos:** El script ahora cuenta todos los archivos antes de empezar para proporcionar una barra de progreso real.
- **Reporte de Progreso (X de Y):** Logs más claros que indican exactamente cuántos archivos faltan por procesar.
- **Contador Unificado:** Mejora en el seguimiento de archivos procesados (incluyendo fallos y archivos movidos).

## [0.13] - 2026-04-04
### Added
- **Regla de Seguridad de Contenido:** El script ya no mueve archivos (PDF, EPUB, Genéricos) si no se puede extraer contenido suficiente para una clasificación confiable.
- **Validación de Texto:** Se requiere un mínimo de ~20 caracteres de texto útil antes de llamar a la IA.
- **Fallback Estricto:** Los errores de lectura ahora provocan que el archivo permanezca en la carpeta 'Unsorted' para revisión manual.

## [0.12] - 2026-04-03
### Added
- **Soporte de Texto para Genéricos:** Extracción de contenido de DOCX, TXT, MD, HTML y HTM.
- **Mecanismo de 'NEED_MORE':** La IA ahora puede solicitar más fragmentos de texto si el inicial es insuficiente para clasificar.
- **Reintentos Automáticos:** Lógica de reintento (hasta 3 veces) con desplazamiento de offset en el archivo.
- **Robustez de Fallback:** Mejor manejo de archivos sin contenido o con errores de lectura.

## [0.11] - 2026-04-03
### Added
- **Guardado por Lotes:** Escritura en disco (Commit) optimizada para realizarse cada 15 archivos procesados.
- **Reporte de Progreso:** Mensajes de control visual cada 15 archivos.
- **Commit de Seguridad:** Se fuerza el guardado al finalizar el proceso principal para evitar pérdida de datos.

## [0.10] - 2026-04-03
### Added
- **Inteligencia de Nombres:** Extracción automática de autores desde el nombre de archivo (Patrón: Autor - Titulo).
- **Persistencia de Fallback:** Los archivos genéricos (DOC, TXT, HTM) ahora usan la caché SQL basándose en el autor extraído del nombre.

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
