# Sorter v0.16
Organizador automático de biblioteca personal.

Este script escanea una carpeta de archivos "Unsorted" y utiliza el modelo **Gemma** (vía Ollama) para clasificar y mover los archivos a sus carpetas correspondientes según su contenido o metadatos.

## Características
- **IA Local:** Usa Gemma para decidir la categoría basándose en el contenido del PDF, metadatos de Audio o fragmentos de texto.
- **Clasificación por Contenido:** Soporta extracción de texto de DOCX, TXT, MD y HTML para archivos con nombres genéricos.
- **Reintentos Inteligentes:** La IA puede solicitar más contexto (`NEED_MORE`) si el primer fragmento no es suficiente.
- **Base de Datos SQLite:** Guarda cada autor clasificado para no repetir el trabajo en el futuro.
- **Multi-formato:** Soporta PDFs, EPUBs, DOCX y archivos multimedia (MP3, MKV, etc.).

## Requisitos
- Python 3.10+
- Ollama con el modelo `gemma4:e4b`
- Librerías: `pypdf`, `tinytag`, `ollama`

## Uso
```bash
python sort_by_gemma.py [--no-hibernate]
```
Por defecto, el script hibernará el equipo al terminar la tarea. Usa `--no-hibernate` para evitarlo.
