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

def log_print(mensaje):

    with log_lock:
        print(mensaje)
        try:
            with sqlite3.connect(DB_PATH, timeout=5) as c:
                c.execute("INSERT INTO logs (mensaje) VALUES (?)", (mensaje,))
        except Exception:
            pass # Falla silenciosa para no interrumpir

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
    
    prompt = f"""Instrucción: Clasifica este archivo.
IDs: 01 (Tecnico), 02 (Ficcion), 03 (Cursos), 04 (Media).
Responde ESTRICTAMENTE usando este formato exacto: ID|Autor - Titulo
Ejemplo: 02|Stephen King - El Resplandor
No incluyas introducciones ni la palabra 'CATEGORIA'.

Archivo: {archivo}
Texto: {cuerpo[:1500]}"""
    try:
        response = ollama.generate(model='llama3.2:1b', prompt=prompt, keep_alive="-1m")
        res = str(response.get('response', '')).strip()
        log_print(f"🤖 RESPUESTA IA ({archivo}): {res}")
        
        # Robust parsing
        if "|" in res: 
            p = res.split('|', 1)
            # Extract just the 2-digit number (01, 02, etc.) safely from the left side
            cat_raw = p[0].strip()
            cat_match = re.search(r'(0[1-4])', cat_raw)
            cat = cat_match.group(1) if cat_match else cat_raw[:2]
            
            # Clean up the name side
            nn = p[1].strip()
            if nn.lower().startswith("nuevo_nombre:") or nn.lower().startswith("autor - titulo:"): 
                nn = nn.split(":", 1)[1].strip()
            
            log_print(f"   ✅ [Parser] Clasificación Exitosa: Categoría '{cat}' asignada -> '{nn}'")
            return cat, nn
        
        # Fallback regex if it completely ignores the pipe syntax
        fallback = re.search(r'(0[1-4]).*?(?:NUEVO_NOMBRE|nombre|:| )[- ]*(.*)', res, re.IGNORECASE | re.DOTALL)
        if fallback:
            cat, nn = fallback.group(1), fallback.group(2).strip()
            log_print("   ⚠️ [Rescate Regex] La IA desobedeció el formato. Modo recuperación activado:")
            log_print(f"      -> Categoría extraída: '{cat}' | Nombre extraído: '{nn}'")
            return cat, nn
            
        log_print("   ❌ [Parser] Ruptura Total: La IA desobedeció todas las instrucciones. Ignorando archivo temporalmente.")
            
    except Exception as e: log_print(f"❌ Error crítico en motor IA ({archivo}): {e}")
    return None, archivo

def extract_isbn(text):
    match = re.search(r'(?:ISBN[-: ]*)?((?:978)?[- \d]{9,17}[\dX])', text, re.IGNORECASE)
    if match:
        isbn = re.sub(r'[\-\s]', '', match.group(1))
        if len(isbn) in (10, 13): return isbn
    return None

def clasificar_con_api_isbn(isbn, archivo):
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
                nn = f"{autor} - {titulo}"
                
                sub_texto = " ".join([s["name"].lower() for s in b.get("subjects", [])])
                cat = None
                if any(k in sub_texto for k in ["programming", "computer", "linux", "software", "tecnolog", "mathematic", "science", "coding"]): cat = "01"
                elif any(k in sub_texto for k in ["fiction", "novel", "fantasy", "mystery", "thriller", "literary", "literature", "comic", "story"]): cat = "02"
                elif any(k in sub_texto for k in ["course", "education", "study", "learning", "training", "tutorial"]): cat = "03"
                    
                if cat:
                    log_print(f"🌐 API OpenLibrary (ISBN {isbn}): {cat} | {nn}")
                    return cat, nn
                return clasificar_con_gemma(f"Titulo: {titulo}, Autor: {autor}, Temas: {sub_texto}", archivo)
    except Exception as e: log_print(f"❌ Error API OpenLibrary: {e}")
    return None, archivo

def analizar_pdf(ruta, archivo):
    try:
        texto = PdfReader(ruta, strict=False).pages[0].extract_text()
        if (not texto or len(texto.strip()) < 20) and OCR_AVAILABLE:
            log_print(f"📷 Iniciando OCR (Fallback) para: {archivo}")
            images = convert_from_path(ruta, first_page=1, last_page=2)
            texto = " ".join([pytesseract.image_to_string(img) for img in images])
            
        t_limpio = limpiar_markup(texto)
        isbn = extract_isbn(t_limpio)
        if isbn:
            cat, nn = clasificar_con_api_isbn(isbn, archivo)
            if cat and cat not in ("NEED_MORE", "NEED_CONTENT"): return cat, nn
                
        return clasificar_con_gemma(t_limpio, archivo)
    except Exception:
        return None, archivo

def worker_ia(tarea):
    if stop_event.is_set(): return
    
    conn, ruta_full, archivo, ext, _, es_media, autor_meta = tarea

    cat, nn = None, archivo
    try:
        if es_media:
            tag = TinyTag.get(ruta_full)
            info = f"Tag: {tag.title} - {tag.artist}"
            cat, nn = clasificar_con_gemma(info, archivo, es_media=True)
        elif ext == ".pdf": cat, nn = analizar_pdf(ruta_full, archivo)
        else: log_print(f"⏩ Saltado (Formato no PDF/Media): {archivo}")

        finalizar_procesamiento(conn, ruta_full, archivo, ext, cat, nn, autor_meta)
    except Exception as e:
        log_print(f"❌ Error Worker ({archivo}): {e}")
        registrar_intento_fallido(conn, ruta_full)

def finalizar_procesamiento(conn, ruta, archivo, ext, cat, nn, autor):
    if cat in DESTINOS:
        limpiar_intento_fallido(conn, ruta)
        if autor and autor != DESCONOCIDO and autor.lower() not in AUTORES_IGNORE:
            guardar_autor_db(conn, autor, cat)
        nn = re.sub(r'[\\/*?:"<>|]', '', str(nn)).replace(" ", "_")
        if not nn.lower().endswith(ext): nn += ext
        dest = os.path.join(DESTINOS[cat], nn)
        c = 1
        while os.path.exists(dest):
            dest = os.path.join(DESTINOS[cat], f"{c}_{nn}"); c += 1
        shutil.move(ruta, dest); log_print(f"✅ OK: {os.path.basename(dest)}")
    else:
        registrar_intento_fallido(conn, ruta)
        log_print(f"⚠️ No se pudo clasificar: {archivo}. Ignorando por 10 días.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-hibernate', action='store_true')
    parser.add_argument('--force', action='store_true', help="Ignorar caché y conteo de archivos para forzar escaneo")
    args = parser.parse_args()
    
    total = sum([len(f) for _, _, f in os.walk(PATH_UNSORTED)])
    conn = init_db()
    if obtener_estado_carpeta(conn, PATH_UNSORTED) == total and not args.force:
        log_print(f"✅ Sin cambios ({total} archivos)."); conn.close(); exit(0)

    log_print(f"🚀 Sorter v0.26 - IA Only Mode | {datetime.now().strftime('%H:%M:%S')}")
    
    # 1. SCAN AND RUN CONVERSIONS IF NECESSARY
    import sys
    import subprocess
    ext_counters = {
        "epub": False, "html": False, "htm": False, 
        "doc": False, "docx": False, "lit": False, 
        "mobi": False, "rtf": False, "opf": False, "txt": False
    }
    
    log_print("🔍 Pre-scanning folder closely for formats needing conversion to PDF...")
    for r, ds, fs in os.walk(PATH_UNSORTED):
        for f in fs:
            e = os.path.splitext(f)[1].lower()
            if e in ext_counters: ext_counters[e] = True
            
    if ext_counters["epub"]: 
        log_print("🔄 Auto-converting EPUBs..."); subprocess.run([sys.executable, "Convert epubtoPdf.py"])
    if ext_counters["html"] or ext_counters["htm"]: 
        log_print("🔄 Auto-converting HTMLs..."); subprocess.run([sys.executable, "Convert htmltoPdf.py"])
    if ext_counters["doc"] or ext_counters["docx"]: 
        log_print("🔄 Auto-converting Word Docs..."); subprocess.run([sys.executable, "Convert doctoPdf.py"])
    if ext_counters["lit"]: 
        log_print("🔄 Auto-converting LITs..."); subprocess.run([sys.executable, "Convert littoPdf.py"])
    if ext_counters["mobi"]: 
        log_print("🔄 Auto-converting MOBIs..."); subprocess.run([sys.executable, "Convert mobitoPdf.py"])
    if ext_counters["rtf"]: 
        log_print("🔄 Auto-converting RTFs..."); subprocess.run([sys.executable, "Convert rtftoPdf.py"])
    if ext_counters["opf"]: 
        log_print("🔄 Auto-converting OPFs..."); subprocess.run([sys.executable, "Convert opftoPdf.py"])
    if ext_counters["txt"]: 
        log_print("🔄 Auto-converting TXTs..."); subprocess.run([sys.executable, "Convert txttoPdf.py"])

    # Recalibrate total in case the converters deleted/created files
    total = sum([len(f) for _, _, f in os.walk(PATH_UNSORTED)])
    
    try:
        for r, ds, fs in os.walk(PATH_UNSORTED):
            if stop_event.is_set(): break
            for f in fs:
                if stop_event.is_set(): break
                ext = os.path.splitext(f)[1].lower()
                ruta = os.path.join(r, f).replace("\\", "/")
                
                # EXTRACCIÓN AUTOMATIZADA DE ARCHIVOS COMPRIMIDOS
                if ext in ('.zip', '.cbz'):
                    try:
                        log_print(f"📦 Extrayendo archivo: {f}")
                        con_zip = zipfile.ZipFile(ruta, 'r')
                        con_zip.extractall(r)
                        con_zip.close()
                        os.remove(ruta)
                        registrar_intento_fallido(conn, ruta)
                        continue
                    except Exception as e:
                        log_print(f"❌ Error extrayendo {f}: {e}")
                        continue

                # Si no usamos --force, revisamos los 10 días de espera
                if not args.force and not puedo_reintentar_archivo(conn, ruta): continue
                
                cat, autor = None, DESCONOCIDO
                if " - " in f:
                    posible = f.split(" - ")[0].strip()
                    if posible.lower() not in AUTORES_IGNORE:
                        autor = posible
                        # Instant bypass for perfectly formatted media files
                        if ext in EXTENSIONES_MEDIA:
                            cat = "04"
                        else:
                            cat = obtener_autor_db(conn, autor)
                
                if cat: finalizar_procesamiento(conn, ruta, f, ext, cat, f, autor)
                else: 
                    # Procesamiento secuencial directo
                    worker_ia((conn, ruta, f, ext, os.path.basename(r), ext in EXTENSIONES_MEDIA, autor))
                
        log_print("⌛ Escaneo y procesamiento de todos los archivos completado con éxito.")
        
    except KeyboardInterrupt:
        log_print("🛑 Detención de emergencia (CTRL+C) recibida. Cancelando procesamiento restante...")
        stop_event.set()
    finally:
        actualizar_estado_carpeta(conn, PATH_UNSORTED, total)
        conn.close()
        log_print("⛔ Script detenido.")
        if stop_event.is_set():
            os._exit(1) # Salida forzada para evitar que hilos fantasma sigan ejecutando