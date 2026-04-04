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
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sesiones (
            ruta TEXT PRIMARY KEY,
            total_archivos INTEGER,
            ultima_ejecucion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS intentos_fallidos (
            ruta_archivo TEXT PRIMARY KEY,
            fecha_intento TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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
    # No hacemos commit aquí para permitir guardado por lotes

def obtener_estado_carpeta(conn, ruta):
    """Retorna el último conteo de archivos registrado."""
    cursor = conn.cursor()
    cursor.execute("SELECT total_archivos FROM sesiones WHERE ruta = ?", (ruta,))
    res = cursor.fetchone()
    return res[0] if res else None

def actualizar_estado_carpeta(conn, ruta, count):
    """Actualiza la sesión con el conteo actual."""
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO sesiones (ruta, total_archivos) VALUES (?, ?)", (ruta, count))
    conn.commit()

def puedo_reintentar_archivo(conn, ruta_archivo):
    """Verifica si el archivo puede ser procesado (o si está en cooldown)."""
    cursor = conn.cursor()
    cursor.execute("SELECT (julianday('now') - julianday(fecha_intento)) FROM intentos_fallidos WHERE ruta_archivo = ?", (ruta_archivo,))
    res = cursor.fetchone()
    if res and res[0] < 10: return False # Menos de 10 días
    return True

def registrar_intento_fallido(conn, ruta_archivo):
    """Marca un archivo como fallido/ignorado."""
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO intentos_fallidos (ruta_archivo, fecha_intento) VALUES (?, CURRENT_TIMESTAMP)", (ruta_archivo,))

def limpiar_intento_fallido(conn, ruta_archivo):
    """Elimina la marca de fallo si el archivo ya pudo clasificarse."""
    cursor = conn.cursor()
    cursor.execute("DELETE FROM intentos_fallidos WHERE ruta_archivo = ?", (ruta_archivo,))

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

def extraer_texto_docx(ruta, offset=0, length=2000):
    """Extrae texto de un archivo .docx usando zipfile y ElementTree."""
    try:
        NAMESPACE = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        textos = []
        with zipfile.ZipFile(ruta, 'r') as z:
            with z.open('word/document.xml') as f:
                root = ET.fromstring(f.read())
                for node in root.findall('.//w:t', NAMESPACE):
                    if node.text: textos.append(node.text)
        
        full_text = " ".join(textos)
        return full_text[offset:offset+length]
    except Exception as e:
        return f"Error leyendo DOCX: {e}"

def extraer_texto_plano(ruta, offset=0, length=2000):
    """Lee un fragmento de un archivo de texto plano (TXT, MD, HTML)."""
    try:
        # Intentar UTF-8, fallback a latin-1
        try:
            with open(ruta, 'r', encoding='utf-8') as f:
                f.seek(offset)
                return f.read(length)
        except UnicodeDecodeError:
            with open(ruta, 'r', encoding='latin-1') as f:
                f.seek(offset)
                return f.read(length)
    except Exception as e:
        return f"Error leyendo archivo de texto: {e}"

autores_conocidos = {}  # Cache en memoria para la sesión actual
parser = argparse.ArgumentParser()
parser.add_argument('--no-hibernate', action='store_true')
args = parser.parse_args()

def log_print(mensaje, force=False):
    print(mensaje)

def limpiar_nombre(nombre):
    nombre = re.sub(r'[\\/*?:"<>|]', '', str(nombre))
    return nombre.replace(" ", "_")

def clasificar_con_gemma(info_contexto, archivo, carpeta, es_media=False, intento=1):
    tipo_doc = "MULTIMEDIA (Audio/Video)" if es_media else "DOCUMENTO (PDF/GENÉRICO)"
    cuerpo_debug = info_contexto[:1000].replace('\n', ' ').strip()
    
    # --- BLOQUE DE DEBUG RESTAURADO Y MEJORADO ---
    log_print("=" * 70)
    log_print(f"🔍 DEBUG - ENVIANDO A GEMMA 4 ({tipo_doc}) - INTENTO {intento}")
    log_print(f"   📂 CARPETA: {carpeta}")
    log_print(f"   📄 ARCHIVO: {archivo}")
    log_print(f"   📝 INFO ENVIADA: {cuerpo_debug[:500]}...")
    log_print("-" * 70)
    
    prompt = f"""Responde SOLO en formato: CATEGORIA|NUEVO_NOMBRE
    Categorías: 01 (Técnico), 02 (Ficción), 03 (Cursos), 04 (Media/Ocio).
    REGLA CRÍTICA: Si el archivo es Audio o Video (MULTIMEDIA), la categoría DEBE ser 04.
    REGLA DE CONTEXTO: Si el fragmento es insuficiente para clasificarlo, responde SOLO: NEED_MORE
    TIPO: {tipo_doc} | Archivo: {archivo} | Carpeta: {carpeta}
    Contenido/Meta: {info_contexto}
    Nombre Sugerido: Autor-Titulo_Corto (guiones bajos)."""
    
    try:
        response = ollama.generate(model='gemma4:e4b', prompt=prompt, keep_alive="-1m")
        res = response['response'].strip()
        log_print(f"🤖 RESPUESTA IA: {res}")
        if res == "NEED_MORE":
            return "NEED_MORE", archivo
        if "|" in res:
            partes = res.split('|')
            return partes[0].strip(), partes[1].strip()
        return None, archivo # IA no devolvió formato correcto
    except Exception as e:
        log_print(f"❌ Error en Ollama: {e}")
    return None, archivo

# --- PRE-ESCANEADO ---
log_print("🔍 Escaneando carpeta UNSORTED...")
total_archivos = sum([len(archivos) for _, _, archivos in os.walk(PATH_UNSORTED)])
log_print(f"📦 Total actual de archivos: {total_archivos}")

conn = init_db()
ultimo_conteo = obtener_estado_carpeta(conn, PATH_UNSORTED)

if ultimo_conteo == total_archivos:
    log_print(f"✅ Sin cambios detectados desde la última vez ({ultimo_conteo} archivos).")
    log_print("🛑 Finalizando proceso para ahorrar recursos.")
    conn.close()
    exit(0)

log_print(f"🚀 Sorter v0.16 - Cooling Optimization Enabled | {datetime.now().strftime('%H:%M:%S')}")
log_print("-" * 70)

archivo_count = 0

for raiz, carpetas, archivos in os.walk(PATH_UNSORTED):
    for archivo in archivos:
        ext = os.path.splitext(archivo)[1].lower()
        ruta_full = os.path.join(raiz, archivo).replace("\\", "/")
        parent_folder = os.path.basename(raiz)
        cat, nuevo_nombre, autor_detectado = None, archivo, "Desconocido"

        try:
            # --- 0. CHEQUEO DE REINTENTO (10 DÍAS) ---
            if not puedo_reintentar_archivo(conn, ruta_full):
                archivo_count += 1
                log_print(f"⏳ Ignorando: {archivo} (Mantenido en Unsorted por <10 días)")
                continue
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
                        texto = reader.pages[0].extract_text()
                        if texto and len(texto.strip()) > 20:
                            cat, nuevo_nombre = clasificar_con_gemma(texto, archivo, parent_folder)
                        else:
                            log_print(f"⚠️ PDF sin texto suficiente: {archivo}. No se moverá.")
                except Exception as e:
                    log_print(f"❌ Error leyendo PDF {archivo}: {e}. Se queda en Unsorted.")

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
                        if autor_detectado != "Desconocido" or titulo_detectado != "Sin Titulo":
                            info_contexto = f"EPUB - Titulo: {titulo_detectado}, Autor: {autor_detectado}, Archivo: {archivo}"
                            cat, nuevo_nombre = clasificar_con_gemma(info_contexto, archivo, parent_folder)
                        else:
                            log_print(f"⚠️ EPUB sin metadatos: {archivo}. No se moverá.")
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

            # --- CASO GENÉRICO (DOC, TXT, etc.) ---
            else:
                # 1. Intentar por nombre (Autor - Titulo)
                if " - " in archivo:
                    posible_autor = archivo.split(" - ")[0].strip()
                    if posible_autor.lower() not in AUTORES_IGNORE:
                        autor_detectado = posible_autor
                        if autor_detectado in autores_conocidos:
                            cat = autores_conocidos[autor_detectado]
                        else:
                            cat = obtener_autor_db(conn, autor_detectado)
                            if cat: autores_conocidos[autor_detectado] = cat
                
                # 2. Si no hay autor o no está en DB, intentar por contenido (Retries soportados)
                if not cat:
                    offset = 0
                    for intento in range(1, 4):  # Máximo 3 intentos
                        snippet = ""
                        if ext == ".docx":
                            snippet = extraer_texto_docx(ruta_full, offset=offset)
                        elif ext in ('.txt', '.md', '.html', '.htm'):
                            snippet = extraer_texto_plano(ruta_full, offset=offset)
                        
                        if not snippet or len(snippet.strip()) < 20:
                            # Ya no hacemos fallback por nombre si no hay contenido
                            log_print(f"⚠️ Falta contenido en Genérico para: {archivo}. Se queda en Unsorted.")
                            break
                        
                        cat, nuevo_nombre = clasificar_con_gemma(snippet, archivo, parent_folder, intento=intento)
                        
                        if cat != "NEED_MORE":
                            break
                        
                        log_print(f"🔄 Gemma pidió más contenido (Intento {intento} solicitado).")
                        offset += 2000 # Avanzar al siguiente bloque

            # --- MOVIMIENTO O REGISTRO FINAL ---
            if cat in DESTINOS:
                limpiar_intento_fallido(conn, ruta_full)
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
            else:
                # Si llegamos aquí y no hay categoría, marcamos para no molestar en 10 días
                registrar_intento_fallido(conn, ruta_full)
                
                # --- PROGRESO ---
                archivo_count += 1
                if archivo_count % 15 == 0:
                    conn.commit()
                    log_print(f"💾 PUNTO DE CONTROL: Datos guardados (Progreso: {archivo_count} de {total_archivos})\n")

        except Exception as e:
            archivo_count += 1
            log_print(f"❌ Error crítico en {archivo}: {e}")

log_print("✨ Tarea completada.")
actualizar_estado_carpeta(conn, PATH_UNSORTED, total_archivos)
conn.close()

if not args.no_hibernate:
    log_print("💤 Hibernando en 10 segundos...")
    time.sleep(10)
    os.system("shutdown /h")