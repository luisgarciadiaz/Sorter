# Sorter v0.26
Organizador automático de biblioteca personal.

Este script escanea recursivamente una carpeta de archivos "Unsorted" y utiliza el modelo **Gemma** (vía Ollama) para clasificar y mover los archivos a sus carpetas correspondientes. 

## Características
- **Auto-Conversión Universal:** Pre-procesa automáticamente archivos `.epub`, `.html`, `.doc`, `.docx`, `.lit`, `.mobi`, `.rtf`, `.opf` y `.txt` convirtiéndolos todos silenciosamente a formato PDF unificado antes del escaneo.
- **IA Local Limpia:** Usa Gemma para decidir la categoría basándose estrictamente en el contenido PDF pre-limpiado y estructurado, reduciendo errores.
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
