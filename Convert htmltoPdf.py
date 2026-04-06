import os
import glob
import subprocess
import re

TARGET_FOLDER = r"D:\02 Library\Unsorted"
EXT_HTML = "*.html"
EXT_HTM = "*.htm"

def get_calibre():
    calibre_bin_paths = [
        "ebook-convert", 
        r"C:\Program Files\Calibre2\ebook-convert.exe",
        r"C:\Program Files (x86)\Calibre2\ebook-convert.exe"
    ]
    for path in calibre_bin_paths[:5]:
        try:
            subprocess.run([path, "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            return path
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
    return None

def convert_single_html(html_path, calibre_path):
    base_name = os.path.splitext(html_path)[0]
    out_pdf = f"{base_name}.pdf"
    print(f"🔄 Converting single file: '{os.path.basename(html_path)}'")
    
    result = subprocess.run([calibre_path, html_path, out_pdf], capture_output=True, text=True)
    if result.returncode == 0:
        print(f"✅ Successfully created: '{os.path.basename(out_pdf)}'")
        try:
            os.rename(html_path, html_path + ".to_be_deleted")
            print("📁 Marked original single HTML for deletion.")
        except Exception as e:
            print(f"❌ Could not mark for deletion {html_path}: {e}")
    else:
        print(f"⚠️ Failed to convert '{html_path}'. Error detail:\n{result.stderr}")

def _create_merged_html(html_files, merged_path):
    with open(merged_path, "w", encoding="utf-8", errors="ignore") as outfile:
        outfile.write("<html><head><meta charset='utf-8'></head><body>\n")
        for h in html_files:
            with open(h, "r", encoding="utf-8", errors="ignore") as infile:
                content = infile.read()
                body_match = re.search(r'<body[^>]*>(.*?)</body>', content, re.IGNORECASE | re.DOTALL)
                if body_match:
                    outfile.write(body_match.group(1) + "\n<div style='page-break-after: always;'></div>\n")
                else:
                    outfile.write(content + "\n<div style='page-break-after: always;'></div>\n")
        outfile.write("\n</body></html>")

def merge_and_convert_folder(folder_path, calibre_path):
    # Encontrar html y htm
    html_files = glob.glob(os.path.join(folder_path, EXT_HTML)) + glob.glob(os.path.join(folder_path, EXT_HTM))
    if not html_files:
        return

    # Usar un ordenamiento "natural" (para que 'capitulo 2' vaya antes que 'capitulo 10')
    def natural_keys(text):
        return [int(c) if c.isdigit() else c.lower() for c in re.split(r'(\d+)', text)]
    html_files.sort(key=natural_keys)

    folder_name = os.path.basename(folder_path)
    out_pdf = os.path.join(TARGET_FOLDER, f"{folder_name}.pdf")
    merged_path = os.path.join(folder_path, "_merged_temp_book.html")
    
    print(f"🔄 Subfolder found: '{folder_name}'. Merging {len(html_files)} HTML files into single PDF...")
    
    _create_merged_html(html_files, merged_path)

    result = subprocess.run([calibre_path, merged_path, out_pdf], capture_output=True, text=True)

    if result.returncode == 0:
        print(f"✅ Successfully created merged PDF: '{folder_name}.pdf'")
        # Limpieza
        try:
            os.rename(merged_path, merged_path + ".to_be_deleted")
        except Exception:
            pass
        for h in html_files:
            try:
                os.rename(h, h + ".to_be_deleted")
            except Exception:
                pass
        
        # Eliminar carpeta original si quedó vacía (solo borra si está vacía)
        try:
            os.rmdir(folder_path)
            print(f"🗑️ Deleted empty folder '{folder_name}'.")
        except OSError:
            print(f"ℹ️ Folder '{folder_name}' kept (it contains images or other non-HTML files).")
    else:
        print(f"⚠️ Failed to convert merged folder '{folder_name}'. Error detail:\n{result.stderr}")
        try:
            os.rename(merged_path, merged_path + ".to_be_deleted")
        except Exception:
            pass

if __name__ == "__main__":
    calibre_executable = get_calibre()
    if not calibre_executable:
        print("❌ Error: Calibre's 'ebook-convert' tool was not found.")
        print("💡 To use this script, please install Calibre (https://calibre-ebook.com/download_windows).")
        import sys
        sys.exit(1)

    print(f"Scanning '{TARGET_FOLDER}' for HTML files...")
    
    limit_counter = 0

    # 1. Archivos HTML sueltos en la carpeta principal
    loose_files = glob.glob(os.path.join(TARGET_FOLDER, EXT_HTML)) + glob.glob(os.path.join(TARGET_FOLDER, EXT_HTM))
    if loose_files:
        print(f"🔔 Procesando {len(loose_files)} archivos HTML...")
        for f in loose_files[:100]:
            convert_single_html(f, calibre_executable)

    # 2. Archivos HTML estructurados en subcarpetas (ej: libro partido en partes)
    for root, dirs, files in os.walk(TARGET_FOLDER, topdown=False):
        if limit_counter >= 5: break
        if root == TARGET_FOLDER:
            continue
            
        # Contar archivos HTML en la subcarpeta
        html_cnt = len(glob.glob(os.path.join(root, EXT_HTML)) + glob.glob(os.path.join(root, EXT_HTM)))
        if html_cnt > 0:
            merge_and_convert_folder(root, calibre_executable)
            limit_counter += 1

    print("✅ Finished processing HTML files.")
