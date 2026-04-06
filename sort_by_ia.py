import os
import shutil
import ollama
import re
import argparse
import time
import sqlite3
import zipfile
import threading
import urllib.request
import json
import sys
import xml.etree.ElementTree as ET
from pypdf import PdfReader
from tinytag import TinyTag
from datetime import datetime

try:
    import pytesseract
    from pdf2image import convert_from_path
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

# --- CONFIGURACIÓN ---
PATH_UNSORTED = r"D:/02 Library/Unsorted"
DESTINOS = {
    "01": r"D:/02 Library/01 Technical and Programming",
    "02": r"D:/02 Library/02 Kindle and Fiction",
    "03": r"D:/02 Library/03 Training and Courses",
    "04": r"D:/02 Library/04 Audiobooks"
}

AUTORES_IGNORE = ["administrador", "administrator", "admin", "user", "unknown", "microsoft", "word", "pdfcreator", "default", "nombre", "usuario", "nombre.usuario"]
EXTENSIONES_MEDIA = ('.mp3', '.m4a', '.wav', '.mp4', '.mkv', '.avi', '.mov')
SIN_TITULO = "Sin Titulo"
DESCONOCIDO = "Desconocido"

# --- LOCKS Y LOGGING ---
DB_PATH = "sorter_metadata.sqlite"
db_lock = threading.Lock()
log_lock = threading.Lock()
stop_event = threading.Event()
log_db_enabled = True
DEBUG_LOG_FILE = "debug.log"

def log_print(mensaje, log_db=True):
    global log_db_enabled
    log_db_enabled = log_db
    
    with log_lock:
        print(mensaje)
        try:
            with open(DEBUG_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(mensaje + "\n")
        except Exception:
            pass
        if log_db:
            try:
                with sqlite3.connect(DB_PATH, timeout=5) as c:
                    c.execute("INSERT INTO logs (mensaje) VALUES (?)", (mensaje,))
            except Exception:
                pass

def init_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    cursor = conn.cursor()
    cursor.execute('CREATE TABLE IF NOT EXISTS autores (nombre TEXT PRIMARY KEY, categoria TEXT, fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
    cursor.execute('CREATE TABLE IF NOT EXISTS sesiones (ruta TEXT PRIMARY KEY, total_archivos INTEGER, ultima_ejecucion TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
    cursor.execute('CREATE TABLE IF NOT EXISTS intentos_fallidos (ruta_archivo TEXT PRIMARY KEY, fecha_intento TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
    cursor.execute('CREATE TABLE IF NOT EXISTS logs (id INTEGER PRIMARY KEY AUTOINCREMENT, mensaje TEXT, fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
    conn.commit()
    return conn


def obtener_autor_db(conn, nombre_autor):
    with db_lock:
        cursor = conn.cursor()
        cursor.execute("SELECT categoria FROM autores WHERE nombre = ?", (nombre_autor,))
        res = cursor.fetchone(); return res[0] if res else None

def guardar_autor_db(conn, nombre_autor, categoria):
    with db_lock:
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO autores (nombre, categoria) VALUES (?, ?)", (nombre_autor, categoria))
        conn.commit()

def obtener_estado_carpeta(conn, ruta):
    with db_lock:
        cursor = conn.cursor()
        cursor.execute("SELECT total_archivos FROM sesiones WHERE ruta = ?", (ruta,))
        res = cursor.fetchone(); return res[0] if res else None

def actualizar_estado_carpeta(conn, ruta, count):
    with db_lock:
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO sesiones (ruta, total_archivos) VALUES (?, ?)", (ruta, count))
        conn.commit()

def puedo_reintentar_archivo(conn, ruta_archivo):
    with db_lock:
        cursor = conn.cursor()
        cursor.execute("SELECT (julianday('now') - julianday(fecha_intento)) FROM intentos_fallidos WHERE ruta_archivo = ?", (ruta_archivo,))
        res = cursor.fetchone()
        return res[0] >= 10 if res else True

def registrar_intento_fallido(conn, ruta_archivo):
    with db_lock:
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO intentos_fallidos (ruta_archivo, fecha_intento) VALUES (?, CURRENT_TIMESTAMP)", (ruta_archivo,))
        conn.commit()

def limpiar_intento_fallido(conn, ruta_archivo):
    with db_lock:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM intentos_fallidos WHERE ruta_archivo = ?", (ruta_archivo,))
        conn.commit()

# --- LIMPIEZA DE BASURA ---
def limpiar_markup(texto):
    """Limpia etiquetas HTML, CSS y fragmentos de código basura."""
    if not texto: return ""
    # Quitar etiquetas <...> e inline CSS de forma agresiva
    texto = re.sub(r'<style.*?>.*?</style>', '', texto, flags=re.DOTALL | re.IGNORECASE)
    texto = re.sub(r'<script.*?>.*?</script>', '', texto, flags=re.DOTALL | re.IGNORECASE)
    texto = re.sub(r'<[^>]+>', ' ', texto)
    # Quitar entidades HTML
    texto = re.sub(r'&[a-z0-9#]+;', ' ', texto, flags=re.IGNORECASE)
    # Quitar múltiples espacios y retornos
    texto = re.sub(r'\s+', ' ', texto).strip()
    return texto

# --- EXTRACCIÓN Y CLASIFICACIÓN IA ---
def clasificar_con_gemma(info_contexto, archivo, es_media=False, intento=1):
    cuerpo = str(info_contexto).strip()
    if len(cuerpo) < 20: return "NEED_CONTENT", archivo
    
    log_print(f"🔍 DEBUG - SUBMITTING ({'MEDIA' if es_media else 'DOC'}) - INT {intento}")
    log_print(f"   📄 ARCHIVO: {archivo}")
    log_print(f"   📝 CONTEXTO CLEAN: {cuerpo[:300]}...")
    
    prompt = f"""Clasifica este archivo por su CONTENIDO, no por el nombre del archivo.
Solo usa el nombre del archivo si no puedes determinarlo del texto.

Categorias:
01 = Tecnico, Programacion, Computacion, Matematicas, Ciencias
02 = Ficcion, Novelas, Literatura, Poesia, Historia, Cuentos, Terror, Fantasía
03 = Cursos, Educacion, Tutoriales, Manuales Escolares
04 = Media, Audio, Video, Musica

Responde SOLO con: ID|Autor - Titulo
Ejemplo respuesta: 02|Stephen King - El Resplandor

Texto del documento:
{cuerpo[:15000]}

Nombre archivo (referencia): {archivo}"""
    try:
        response = ollama.generate(model='gemma4:e2b', prompt=prompt, keep_alive="-1m")
        res = str(response.get('response', '')).strip()
        
        # --- NUEVO: SOPORTE PARA MODELOS DEEPSEEK ---
        # DeepSeek-R1 siempre escupe un bloque <think> interno. Debemos purgarlo
        # para que no contamine nuestro parser rígido. Purgamos de principio a fin.
        import re
        res = re.sub(r'<think>.*?</think>', '', res, flags=re.IGNORECASE | re.DOTALL).strip()
        
        log_print(f"🤖 RESPUESTA IA ({archivo}): {res}")
        
        cat = None
        nn = None
        
        if "|" in res:
            parts = res.split("|")
            for i, part in enumerate(parts):
                cat_match = re.search(r'0*([1-4])', part)
                if cat_match and not cat:
                    cat = f"0{cat_match.group(1)}"
                if i > 0 and not nn:
                    nn = part.strip()
                    break
        
        if not cat:
            cat_match = re.search(r'\b(0[1-4])\b', res)
            if cat_match:
                cat = cat_match.group(1)
        
        if cat and nn:
            log_print(f"   ✅ [Parser] Clasificación Exitosa: Categoría '{cat}' asignada -> '{nn}'")
            return cat, nn
        
        log_print(f"   ❌ [Parser] No se pudo parsear respuesta: '{res[:200]}'")
    except Exception as e: 
        import traceback
        log_print(f"❌ Error crítico en motor IA ({archivo}): {e}", log_db=False)
        log_print(f"   [DEBUG] Traceback: {traceback.format_exc()[:500]}", log_db=False)
    return None, archivo

def extract_isbn(text):
    match = re.search(r'(?:ISBN[-: ]*)?((?:978)?[- \d]{9,17}[\dX])', text, re.IGNORECASE)
    if match:
        isbn = re.sub(r'[\-\s]', '', match.group(1))
        if len(isbn) in (10, 13): return isbn
    return None

api_rate_limiter_last_call = 0
API_RATE_LIMIT_DELAY = 1.0

def clasificar_con_api_isbn(isbn, archivo):
    global api_rate_limiter_last_call
    elapsed = time.time() - api_rate_limiter_last_call
    if elapsed < API_RATE_LIMIT_DELAY:
        time.sleep(API_RATE_LIMIT_DELAY - elapsed)
    api_rate_limiter_last_call = time.time()
    
    url = f"https://openlibrary.org/api/books?bibkeys=ISBN:{isbn}&format=json&jscmd=data"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            key = f"ISBN:{isbn}"
            if key in data:
                b = data[key]
                titulo = b.get("title", "")
                autor = b["authors"][0]["name"] if "authors" in b and b["authors"] else DESCONOCIDO
                nn = f"{autor} - {titulo} [{isbn}]"
                
                sub_texto = " ".join([s["name"].lower() for s in b.get("subjects", [])])
                cat = None
                if any(k in sub_texto for k in ["programming", "computer", "linux", "software", "tecnolog", "mathematic", "science", "coding"]): cat = "01"
                elif any(k in sub_texto for k in ["fiction", "novel", "fantasy", "mystery", "thriller", "literary", "literature", "comic", "story"]): cat = "02"
                elif any(k in sub_texto for k in ["course", "education", "study", "learning", "training", "tutorial"]): cat = "03"
                    
                if cat:
                    log_print(f"🌐 API OpenLibrary (ISBN {isbn}): {cat} | {nn}", log_db=False)
                    return cat, nn
                return clasificar_con_gemma(f"Titulo: {titulo}, Autor: {autor}, Temas: {sub_texto}", archivo)
    except Exception as e: log_print(f"❌ Error API OpenLibrary: {e}", log_db=False)
    return None, archivo

def analizar_pdf(ruta, archivo):
    try:
        log_print(f"📄 [DEBUG] Abriendo PDF: {archivo}", log_db=False)
        reader = PdfReader(ruta, strict=False)
        log_print(f"📄 [DEBUG] PDF pages: {len(reader.pages)}", log_db=False)
        texto = "\n".join([page.extract_text() for page in reader.pages])
        log_print(f"📄 [DEBUG] Texto extraído: {len(texto) if texto else 0} chars", log_db=False)
        
        if (not texto or len(texto.strip()) < 20) and OCR_AVAILABLE:
            log_print(f"📷 [DEBUG] Iniciando OCR para: {archivo}")
            images = convert_from_path(ruta, first_page=1, last_page=2)
            texto = " ".join([pytesseract.image_to_string(img) for img in images])
            log_print(f"📷 [DEBUG] OCR completado: {len(texto) if texto else 0} chars", log_db=False)
        elif not texto or len(texto.strip()) < 20:
            log_print(f"⚠️ [DEBUG] Texto insuficiente para: {archivo} (OCR no disponible)", log_db=False)
            
        t_limpio = limpiar_markup(texto)
        isbn = extract_isbn(t_limpio)
        log_print(f"🔍 [DEBUG] ISBN encontrado: {isbn}", log_db=False)
        
        if isbn:
            cat, nn = clasificar_con_api_isbn(isbn, archivo)
            if cat and cat not in ("NEED_MORE", "NEED_CONTENT"): return cat, nn
                
        return clasificar_con_gemma(t_limpio, archivo)
    except Exception as e:
        import traceback
        log_print(f"❌ [DEBUG] Error analyzing PDF {archivo}: {e}", log_db=False)
        log_print(f"   Traceback: {traceback.format_exc()[:500]}", log_db=False)
        return None, archivo

def worker_ia(tarea):
    if stop_event.is_set(): return
    
    conn, ruta_full, archivo, ext, _, es_media, autor_meta = tarea
    log_print(f"🔄 [DEBUG] Procesando: {archivo}", log_db=False)

    cat, nn = None, archivo
    try:
        if es_media:
            log_print(f"🎵 [DEBUG] Leyendo tags media: {archivo}", log_db=False)
            tag = TinyTag.get(ruta_full)
            info = f"Tag: {tag.title} - {tag.artist}"
            log_print(f"🎵 [DEBUG] Tags: {info}", log_db=False)
            cat, nn = clasificar_con_gemma(info, archivo, es_media=True)
        elif ext == ".pdf": 
            cat, nn = analizar_pdf(ruta_full, archivo)
        else: log_print(f"⏩ Saltado (Formato no PDF/Media): {archivo}")

        log_print(f"📋 [DEBUG] Resultado: cat={cat}, nn={nn}", log_db=False)
        finalizar_procesamiento(conn, ruta_full, archivo, ext, cat, nn, autor_meta)
    except Exception as e:
        import traceback
        log_print(f"❌ [DEBUG] Error Worker ({archivo}): {e}", log_db=False)
        log_print(f"   [DEBUG] Traceback: {traceback.format_exc()[:500]}", log_db=False)
        registrar_intento_fallido(conn, ruta_full)

def finalizar_procesamiento(conn, ruta, archivo, ext, cat, nn, autor):
    if cat in DESTINOS:
        log_print(f"📁 [DEBUG] Destino válido: {cat} -> {DESTINOS[cat]}", log_db=False)
        try:
            limpiar_intento_fallido(conn, ruta)
        except Exception as e:
            log_print(f"❌ [DEBUG] Error limpiando intento fallido: {e}", log_db=False)
            
        if autor and autor != DESCONOCIDO and autor.lower() not in AUTORES_IGNORE:
            try:
                guardar_autor_db(conn, autor, cat)
                log_print(f"💾 [DEBUG] Autor guardado: {autor} -> {cat}", log_db=False)
            except Exception as e:
                log_print(f"❌ [DEBUG] Error guardando autor: {e}", log_db=False)
                
        nn_clean = re.sub(r'[\\/*?:"<>|\n\r]', '', str(nn)).replace(" ", "_")
        if not nn_clean.lower().endswith(ext): nn_clean += ext
        dest = os.path.join(DESTINOS[cat], nn_clean)
        log_print(f"📍 [DEBUG] Destino: {dest}", log_db=False)
        
        c = 1
        while os.path.exists(dest):
            dest = os.path.join(DESTINOS[cat], f"{c}_{nn_clean}"); c += 1
            
        try:
            shutil.move(ruta, dest)
            log_print(f"✅ OK: {os.path.basename(dest)}")
        except Exception as e:
            import traceback
            log_print(f"❌ [DEBUG] Error moviendo archivo {archivo}: {e}", log_db=False)
            log_print(f"   [DEBUG] Traceback: {traceback.format_exc()[:500]}", log_db=False)
    else:
        log_print(f"⚠️ No se pudo clasificar: {archivo}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-hibernate', action='store_true')
    parser.add_argument('--force', action='store_true', help="Ignorar caché y conteo de archivos para forzar escaneo")
    args = parser.parse_args()
    
    open(DEBUG_LOG_FILE, "w", encoding="utf-8").close()
    
    total = sum([len(f) for _, _, f in os.walk(PATH_UNSORTED)])
    conn = init_db()

    log_print(f"🚀 Sorter v0.28 - IA Only Mode | {datetime.now().strftime('%H:%M:%S')}")
    
    # Conversions
    import sys
    import subprocess
    ext_counters = {
        ".epub": False, ".html": False, ".htm": False, 
        ".doc": False, ".docx": False, ".lit": False, 
        ".mobi": False, ".rtf": False, ".opf": False, ".txt": False
    }
    
    log_print("🔍 Pre-scanning folder for formats needing conversion...")
    for r, ds, fs in os.walk(PATH_UNSORTED):
        for f in fs:
            e = os.path.splitext(f)[1].lower()
            if e in ext_counters: ext_counters[e] = True
    
    if ext_counters[".doc"] or ext_counters[".docx"]: 
        log_print("⏩ DOC/DOCX conversion disabled (debugging)")
    if ext_counters[".epub"]: 
        log_print("🔄 Converting EPUBs (background)..."); subprocess.Popen([sys.executable, "Convert epubtoPdf.py"])
    if ext_counters[".html"] or ext_counters[".htm"]: 
        log_print("🔄 Converting HTMLs (background)..."); subprocess.Popen([sys.executable, "Convert htmltoPdf.py"])
    if ext_counters[".lit"]: 
        log_print("🔄 Converting LITs (background)..."); subprocess.Popen([sys.executable, "Convert littoPdf.py"])
    if ext_counters[".mobi"]: 
        log_print("🔄 Converting MOBIs (background)..."); subprocess.Popen([sys.executable, "Convert mobitoPdf.py"])
    if ext_counters[".rtf"]: 
        log_print("🔄 Converting RTFs (background)..."); subprocess.Popen([sys.executable, "Convert rtftoPdf.py"])
    if ext_counters[".opf"]: 
        log_print("🔄 Converting OPFs (background)..."); subprocess.Popen([sys.executable, "Convert opftoPdf.py"])
    if ext_counters[".txt"]: 
        log_print("🔄 Converting TXTs (background)..."); subprocess.Popen([sys.executable, "Convert txttoPdf.py"])

    # Recalibrate total in case the converters deleted/created files
    total = sum([len(f) for _, _, f in os.walk(PATH_UNSORTED)])
    log_print(f"📊 [DEBUG] Total archivos a procesar: {total}")
    
    limit_counter = 0
    processed = 0
    skipped = 0
    errors = 0
    try:
        for r, ds, fs in os.walk(PATH_UNSORTED):
            if stop_event.is_set(): break
            for f in fs:
                if stop_event.is_set(): break
                if limit_counter >= 100:
                    log_print("🛑 Límite de 100 archivos alcanzado. Deteniendo...")
                    break
                    
                ext = os.path.splitext(f)[1].lower()
                ruta = os.path.join(r, f).replace("\\", "/")
                log_print(f"🔎 [DEBUG] Examinando: {f} (ext={ext})", log_db=False)
                
                # EXTRACCIÓN AUTOMATIZADA DE ARCHIVOS COMPRIMIDOS
                if ext in ('.zip', '.cbz'):
                    try:
                        log_print(f"📦 Extrayendo archivo: {f}")
                        con_zip = zipfile.ZipFile(ruta, 'r')
                        con_zip.extractall(r)
                        con_zip.close()
                        os.rename(ruta, ruta + ".to_be_deleted")
                        registrar_intento_fallido(conn, ruta)
                        skipped += 1
                        continue
                    except Exception as e:
                        import traceback
                        log_print(f"❌ [DEBUG] Error extrayendo {f}: {e}", log_db=False)
                        log_print(f"   [DEBUG] Traceback: {traceback.format_exc()[:300]}", log_db=False)
                        errors += 1
                        continue

                # Si no usamos --force, revisamos los 10 días de espera
                # if not args.force and not puedo_reintentar_archivo(conn, ruta): 
                #     log_print(f"⏭️ [DEBUG] Saltado (esperando reintento): {f}", log_db=False)
                #     skipped += 1
                #     continue
                
                cat, autor = None, DESCONOCIDO
                if " - " in f:
                    posible = f.split(" - ")[0].strip()
                    if posible.lower() not in AUTORES_IGNORE:
                        autor = posible
                        if ext in EXTENSIONES_MEDIA:
                            cat = "04"
                        else:
                            cat = obtener_autor_db(conn, autor)
                            if cat:
                                log_print(f"📇 [DEBUG] Autor en cache: {autor} -> {cat}", log_db=False)
                
                if ext == ".pdf" or ext in EXTENSIONES_MEDIA:
                    if cat: 
                        log_print(f"📇 [DEBUG] Usando categoria cache: {cat}", log_db=False)
                        finalizar_procesamiento(conn, ruta, f, ext, cat, f, autor)
                    else: 
                        log_print(f"🤖 [DEBUG] Enviando a IA para clasificacion", log_db=False)
                        worker_ia((conn, ruta, f, ext, os.path.basename(r), ext in EXTENSIONES_MEDIA, autor))
                    
                    limit_counter += 1
                    processed += 1
                else:
                    log_print(f"⏩ Saltado IA (Esperando conversión): {f}")
                    skipped += 1
                
        if not stop_event.is_set():
            log_print("⌛ Escaneo y procesamiento de todos los archivos completado con éxito.")
        
    except KeyboardInterrupt:
        log_print("🛑 Detención de emergencia (CTRL+C) recibida. Cancelando procesamiento restante...")
        stop_event.set()
    except Exception as e:
        import traceback
        log_print(f"❌ [DEBUG] Error en main loop: {e}", log_db=False)
        log_print(f"   [DEBUG] Traceback: {traceback.format_exc()[:500]}", log_db=False)
        errors += 1
    finally:
        log_print(f"📊 [DEBUG] Resumen - Procesados: {processed}, Saltados: {skipped}, Errores: {errors}")
        actualizar_estado_carpeta(conn, PATH_UNSORTED, total)
        conn.close()
        log_print("⛔ Script detenido.")
        if stop_event.is_set():
            sys.exit(1)