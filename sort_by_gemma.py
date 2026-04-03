import os
import shutil
import ollama
import re
import argparse
import time
import sqlite3
import zipfile
import xml.etree.ElementTree as ET
from pypdf import PdfReader
from tinytag import TinyTag
from datetime import datetime

# --- CONFIGURACIÓN DE RUTAS ---
PATH_UNSORTED = r"D:/02 Library/Unsorted"
DESTINOS = {
    "01": r"D:/02 Library/01 Technical and Programming",
    "02": r"D:/02 Library/02 Kindle and Fiction",
    "03": r"D:/02 Library/03 Training and Courses",
    "04": r"D:/02 Library/04 Audiobooks"
}

# --- CONFIGURACIÓN ---
AUTORES_IGNORE = ["administrador", "administrator", "admin", "user", "unknown", "microsoft", "word", "pdfcreator", "default", "nombre", "usuario", "nombre.usuario"]
EXTENSIONES_MEDIA = ('.mp3', '.m4a', '.wav', '.mp4', '.mkv', '.avi', '.mov')

# --- BASE DE DATOS ---
DB_PATH = "sorter_metadata.sqlite"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS autores (
            nombre TEXT PRIMARY KEY,
            categoria TEXT,
            fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    return conn

def obtener_autor_db(conn, nombre_autor):
    cursor = conn.cursor()
    cursor.execute("SELECT categoria FROM autores WHERE nombre = ?", (nombre_autor,))
    res = cursor.fetchone()
    return res[0] if res else None

def guardar_autor_db(conn, nombre_autor, categoria):
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO autores (nombre, categoria) VALUES (?, ?)", (nombre_autor, categoria))
    conn.commit()

def leer_metadatos_epub(ruta):
    """Extrae autor y título de un EPUB sin librerías externas."""
    try:
        with zipfile.ZipFile(ruta) as z:
            # 1. Buscar ruta del archivo .opf
            container_xml = z.read("META-INF/container.xml")
            tree = ET.fromstring(container_xml)
            namespace = {"n": "urn:oasis:names:tc:opendocument:xmlns:container"}
            rootfile = tree.find(".//n:rootfile", namespace)
            opf_path = rootfile.get("full-path")
            
            # 2. Leer metadatos del OPF
            opf_xml = z.read(opf_path)
            tree_opf = ET.fromstring(opf_xml)
            ns = {"dc": "http://purl.org/dc/elements/1.1/"}
            
            titulo = tree_opf.find(".//dc:title", ns)
            autor = tree_opf.find(".//dc:creator", ns)
            
            res_titulo = titulo.text if titulo is not None else "Sin Titulo"
            res_autor = autor.text if autor is not None else "Desconocido"
            return res_autor.strip(), res_titulo.strip()
    except Exception:
        return "Desconocido", None

autores_conocidos = {}  # Cache en memoria para la sesión actual
parser = argparse.ArgumentParser()
parser.add_argument('--no-hibernate', action='store_true')
args = parser.parse_args()

def log_print(mensaje, force=False):
    print(mensaje)

def limpiar_nombre(nombre):
    nombre = re.sub(r'[\\/*?:"<>|]', '', str(nombre))
    return nombre.replace(" ", "_")

def clasificar_con_gemma(info_contexto, archivo, carpeta, es_media=False):
    tipo_doc = "MULTIMEDIA (Audio/Video)" if es_media else "DOCUMENTO (PDF)"
    cuerpo_debug = info_contexto[:1000].replace('\n', ' ').strip()
    
    # --- BLOQUE DE DEBUG RESTAURADO Y MEJORADO ---
    log_print("=" * 70)
    log_print(f"🔍 DEBUG - ENVIANDO A GEMMA 4 ({tipo_doc})")
    log_print(f"   📂 CARPETA: {carpeta}")
    log_print(f"   📄 ARCHIVO: {archivo}")
    log_print(f"   📝 INFO ENVIADA: {cuerpo_debug[:500]}...")
    log_print("-" * 70)
    
    prompt = f"""Responde SOLO en formato: CATEGORIA|NUEVO_NOMBRE
    Categorías: 01 (Técnico), 02 (Ficción), 03 (Cursos), 04 (Media/Ocio).
    REGLA CRÍTICA: Si el archivo es Audio o Video (MULTIMEDIA), la categoría DEBE ser 04.
    TIPO: {tipo_doc} | Archivo: {archivo} | Carpeta: {carpeta}
    Contenido/Meta: {cuerpo_debug}
    Nombre: Autor-Titulo_Corto (guiones bajos)."""
    
    try:
        response = ollama.generate(model='gemma4:e4b', prompt=prompt, keep_alive="-1m")
        res = response['response'].strip()
        log_print(f"🤖 RESPUESTA IA: {res}")
        if "|" in res:
            partes = res.split('|')
            return partes[0].strip(), partes[1].strip()
    except Exception as e:
        log_print(f"❌ Error en Ollama: {e}")
    return None, archivo

# --- PROCESO ---
log_print(f"🚀 Sorter v0.9 - Native EPUB Support | {datetime.now().strftime('%H:%M:%S')}")
conn = init_db()

for raiz, carpetas, archivos in os.walk(PATH_UNSORTED):
    for archivo in archivos:
        ext = os.path.splitext(archivo)[1].lower()
        ruta_full = os.path.join(raiz, archivo)
        parent_folder = os.path.basename(raiz)
        cat, nuevo_nombre, autor_detectado = None, archivo, "Desconocido"

        try:
            # --- CASO PDF ---
            if ext == ".pdf":
                try:
                    reader = PdfReader(ruta_full, strict=False)
                    # Autor de metadatos
                    meta = reader.metadata
                    if meta and hasattr(meta, 'get'):
                        raw = meta.get('/Author') or meta.get('author')
                        if raw and not hasattr(raw, 'is_null'):
                            val = str(raw).strip()
                            if val.lower() not in AUTORES_IGNORE: autor_detectado = val
                    
                    if autor_detectado != "Desconocido":
                        # 1. Mirar en memoria
                        if autor_detectado in autores_conocidos:
                            cat = autores_conocidos[autor_detectado]
                            log_print(f"🧠 MEMORIA: {autor_detectado} -> {cat}")
                        else:
                            # 2. Mirar en SQLite
                            cat = obtener_autor_db(conn, autor_detectado)
                            if cat:
                                autores_conocidos[autor_detectado] = cat
                                log_print(f"💾 SQLITE: {autor_detectado} -> {cat}")
                    
                    if not cat:
                        texto = reader.pages[0].extract_text() or "PDF sin texto extraíble"
                        cat, nuevo_nombre = clasificar_con_gemma(texto, archivo, parent_folder)
                except Exception as e:
                    log_print(f"⚠️ Error leyendo PDF {archivo}: {e}")
                    log_print("🔄 Reintentando clasificar por nombre de archivo...")
                    cat, nuevo_nombre = clasificar_con_gemma("PDF CORRUPTO - USAR SOLO NOMBRE", archivo, parent_folder)

            # --- CASO EPUB ---
            elif ext == ".epub":
                try:
                    autor_detectado, titulo_detectado = leer_metadatos_epub(ruta_full)
                    if autor_detectado != "Desconocido":
                        if autor_detectado in autores_conocidos:
                            cat = autores_conocidos[autor_detectado]
                            log_print(f"🧠 MEMORIA: {autor_detectado} -> {cat}")
                        else:
                            cat = obtener_autor_db(conn, autor_detectado)
                            if cat:
                                autores_conocidos[autor_detectado] = cat
                                log_print(f"💾 SQLITE: {autor_detectado} -> {cat}")
                    
                    if not cat:
                        info_contexto = f"EPUB - Titulo: {titulo_detectado}, Autor: {autor_detectado}, Archivo: {archivo}"
                        cat, nuevo_nombre = clasificar_con_gemma(info_contexto, archivo, parent_folder)
                except Exception as e:
                    log_print(f"⚠️ Error leyendo EPUB {archivo}: {e}")

            # --- CASO MULTIMEDIA ---
            elif ext in EXTENSIONES_MEDIA:
                try:
                    tag = TinyTag.get(ruta_full)
                    autor_detectado = tag.artist or "Desconocido"
                    
                    if autor_detectado != "Desconocido":
                        if autor_detectado in autores_conocidos:
                            cat = autores_conocidos[autor_detectado]
                            log_print(f"🧠 MEMORIA: {autor_detectado} -> {cat}")
                        else:
                            cat = obtener_autor_db(conn, autor_detectado)
                            if cat:
                                autores_conocidos[autor_detectado] = cat
                                log_print(f"💾 SQLITE: {autor_detectado} -> {cat}")

                    if not cat:
                        info_media = f"Titulo: {tag.title}, Artista: {tag.artist}, Album: {tag.album}, Carpeta: {parent_folder}"
                        cat, nuevo_nombre = clasificar_con_gemma(info_media, archivo, parent_folder, es_media=True)
                except Exception as e:
                    log_print(f"⚠️ Error metadatos media {archivo}: {e}")

            # --- CASO GENÉRICO (Fallback Universal) ---
            else:
                cat, nuevo_nombre = clasificar_con_gemma("ARCHIVO GENÉRICO - CLASIFICAR POR NOMBRE", archivo, parent_folder)

            # --- MOVIMIENTO FINAL ---
            if cat in DESTINOS:
                if autor_detectado != "Desconocido" and autor_detectado.lower() not in AUTORES_IGNORE:
                    if autor_detectado not in autores_conocidos:
                        autores_conocidos[autor_detectado] = cat
                        guardar_autor_db(conn, autor_detectado, cat)
                        log_print(f"📌 GUARDADO EN DB: {autor_detectado} -> {cat}")
                
                nuevo_nombre = limpiar_nombre(nuevo_nombre)
                if not nuevo_nombre.lower().endswith(ext): nuevo_nombre += ext
                
                dest_final = os.path.join(DESTINOS[cat], nuevo_nombre)
                c = 1
                while os.path.exists(dest_final):
                    dest_final = os.path.join(DESTINOS[cat], f"{c}_{nuevo_nombre}")
                    c += 1
                
                shutil.move(ruta_full, dest_final)
                log_print(f"✅ OK: {os.path.basename(dest_final)}\n")

        except Exception as e:
            log_print(f"❌ Error crítico en {archivo}: {e}")

log_print("✨ Tarea completada.")
conn.close()

if not args.no_hibernate:
    log_print("💤 Hibernando en 10 segundos...")
    time.sleep(10)
    os.system("shutdown /h")