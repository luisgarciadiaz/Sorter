# Sorter v0.27
Organizadora automática de biblioteca personal.

Este script escanea recursivamente una carpeta de archivos "Unsorted" y utiliza modelos de IA local (como **DeepSeek-R1** o **Gemma**) para clasificar y mover los archivos a sus carpetas correspondientes. 

## Características
- **Seguridad Garantizada:** El script ya no elimina archivos originales. Tras una conversión o extracción exitosa, el archivo fuente se renombra con el sufijo `.to_be_deleted` para permitir una revisión manual antes de su limpieza definitiva.
- **Auto-Conversión Universal:** Pre-procesa automáticamente archivos `.epub`, `.html`, `.doc`, `.docx`, `.lit`, `.mobi`, `.rtf`, `.opf` y `.txt` convirtiéndolos todos silenciosamente a formato PDF unificado antes del escaneo.
- **IA Local Limpia:** Usa modelos locales para decidir la categoría basándose estrictamente en el contenido PDF pre-limpiado y estructurado, reduciendo errores.
- **Bypass de Media:** Si detecta un archivo de auto-audio (como `.mp3` o `.m4a`) que ya sigue el estándar `Autor - Titulo`, se mueve automáticamente a Audiobooks sin usar recursos de IA.
- **Base de Datos SQLite:** Guarda cada autor clasificado para no repetir el trabajo en el futuro.

## Requisitos
- Python 3.10+
- **Calibre** (Requiere tener la herramienta `ebook-convert` instalada y en Windows PATH)
- Ollama con el modelo `llama3.2:1b` (o gemma equivalente)
- Librerías: `pypdf`, `tinytag`, `ollama`

## Uso
```bash
python sort_by_ia.py [--no-hibernate]
```
Por defecto, el script hibernará el equipo al terminar la tarea principal. Usa `--no-hibernate` para evitarlo.
