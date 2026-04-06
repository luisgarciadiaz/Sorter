# Changelog

## [0.27] - 2026-04-06
### Changed
- **Política de Seguridad de Archivos:** Se eliminó por completo la eliminación física de archivos (`os.remove`). Ahora, tras una conversión o extracción exitosa, el archivo original se renombra añadiendo el sufijo `.to_be_deleted` para permitir una revisión final por parte del usuario.
- **Logs Informativos:** Se actualizaron todos los mensajes de consola y base de datos para reflejar el estado de "marcado para eliminación" en lugar de "eliminado".

## [0.26] - 2026-04-06
### Added
- **Suite de Conversión Universal:** Introducidos múltiples scripts satélites (`Convert epubtoPdf.py`, `Convert doctoPdf.py`, etc.) que operan mediante Calibre para unificar todo el ecosistema (EPUB, LIT, MOBI, RTF, TXT, HTML, DOCX, OPF) en formato PDF.
- **Auto-Pipeline:** El script principal fue renombrado a `sort_by_ia.py` y ahora intercepta y ejecuta dinámicamente estos convertidores durante el pre-escaneo.
- **Bypass de Rendimiento:** Si un archivo multimedia (mp3, etc.) cumple el estándar `Autor - Titulo.ext`, se auto-deriva instantáneamente a `04 Audiobooks` saltándose la IA y la base de datos por completo.

### Changed
- **Ejecución Single-Threaded:** Se eliminó por completo el sistema de hilos (`ThreadPoolExecutor`) para prevenir conflictos de bloqueo SQLite y cuellos de botella en Ollama.
- **Purga de Código Dúctil:** Se eliminaron cientos de líneas de extracción nativa (XML/Word/TXT genéricos) del script principal, delegando todo el peso de depuración visual a Calibre/PDF.

## [0.25] - 2026-04-04
### Changed
- **Persistencia de Eventos en DB:** Se abandonó la idea de guardarlo en un archivo de texto y se añadió una nueva tabla `logs` directamente en `sorter_metadata.sqlite`. Ahora todo lo que el script imprime se guarda también como registros en la base de datos para fácil consulta y ordenamiento temporal.

## [0.24] - 2026-04-04
### Added
- **Logs Persistentes:** Se introdujo un registro asíncrono temporal en `sorter.log` (posteriormente reemplazado por almacenamiento en DB).

## [0.24] - 2026-04-04
### Added
- **Logs Persistentes:** Se introdujo la creación automática del archivo `sorter.log` dentro del directorio principal. Todas las interacciones de consola (depuración de Gemma, progreso, fallos) ahora se escriben en este archivo de texto en tiempo real de forma segura (Thread-Safe) para permitir auditorías y resolución de problemas asíncronos.

## [0.23] - 2026-04-04
### Added
- **Soporte para Word Antiguo (.doc):** Se añadió una heurística para leer el texto plano dentro de los archivos binarios `.doc` heredados, extrayendo las secuencias de texto legibles sin requerir dependencias pesadas como antiword.

## [0.22] - 2026-04-04
### Added
- **Filtro Anti-Basura:** Se incorporó una función agresiva de limpieza con expresiones regulares (`limpiar_markup`) que remueve etiquetas HTML, bloques CSS y código basura de formatos como HTML o XML interno.
- **Validación Estricta de Formatos Genéricos:** Ahora el script solo intentará extraer texto de archivos soportados oficialmente (`.txt`, `.md`, `.html`, `.htm`, `.docx`, `.doc`), descartando formatos no compatibles. 

## [0.20] - 2026-04-04
### Changed
- **Refactorización de Workers:** Se han dividido las tareas de la IA en funciones especializadas (`analizar_pdf`, `analizar_epub`, `analizar_generico`) para mejorar la estabilidad y legibilidad.
- **Correcciones Técnicas:** Eliminación de parámetros no utilizados y reducción de complejidad cognitiva para un mejor rendimiento en sistemas multi-hilo.

## [0.18] - 2026-04-04
### Changed
- **Frecuencia de Persistencia:** Ahora la base de datos se guarda (`commit`) cada **3 archivos** en lugar de cada 15.
- **Logs de Progreso:** Se ha simplificado la visualización del progreso para que sea más clara y frecuente.

## [0.17] - 2026-04-04
### Fixed
- **BUG CRÍTICO: Persistencia de Éxitos:** Se corrigió un error donde el progreso y el guardado en base de datos (`commit`) solo ocurrían en archivos fallidos. Ahora los éxitos también se guardan en lotes cada 15 archivos.
- **Robustez de Contador:** Sincronización mejorada del contador de progreso global.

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
