# Sorter v0.6
Organizador automático de biblioteca personal.

Este script escanea una carpeta de archivos "Unsorted" y utiliza el modelo **Gemma** (vía Ollama) para clasificar y mover los archivos a sus carpetas correspondientes según su contenido o metadatos.

## Características
- **IA Local:** Usa Gemma para decidir la categoría basándose en el contenido del PDF o tags de audio.
- **Base de Datos SQLite:** Guarda cada autor clasificado para no repetir el trabajo en el futuro.
- **Multi-formato:** Soporta PDFs y archivos multimedia (MP3, MKV, etc.).

## Requisitos
- Python 3.10+
- Ollama con el modelo `gemma4:e4b`
- Librerías: `pypdf`, `tinytag`, `ollama`

## Uso
```bash
python sort_by_gemma.py [--no-hibernate]
```
Por defecto, el script hibernará el equipo al terminar la tarea. Usa `--no-hibernate` para evitarlo.
