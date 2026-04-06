import os
import glob
import sys
import subprocess

TARGET_FOLDER = r"D:\02 Library\Unsorted"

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

def get_libreoffice():
    lo_paths = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        r"C:\Program Files\OpenOffice 4\program\soffice.exe",
        r"C:\Program Files (x86)\OpenOffice 4\program\soffice.exe"
    ]
    for p in lo_paths:
        if os.path.exists(p): return p
    return None

def convert_doc_to_pdf(doc_path, calibre_path, lo_path):
    if os.path.basename(doc_path).startswith("~$"): return False

    base_name = os.path.splitext(doc_path)[0]
    out_pdf = f"{base_name}.pdf"
    ext = os.path.splitext(doc_path)[1].lower()
    
    print(f"🔄 Converting: '{os.path.basename(doc_path)}'")
    
    # Method 1: If it's a DOCX, Calibre natively supports it flawlessly
    if ext == ".docx" and calibre_path:
        res = subprocess.run([calibre_path, doc_path, out_pdf], capture_output=True, text=True)
        if res.returncode == 0:
            print(f"✅ Successfully created: '{os.path.basename(out_pdf)}' (via Calibre)")
            try:
                os.rename(doc_path, doc_path + ".to_be_deleted")
                print("📁 Marked original DOCX for deletion.")
            except Exception: pass
            return True
            
    # Method 2: LibreOffice (Headless). Works for BOTH .doc and .docx
    if lo_path:
        out_dir = os.path.dirname(os.path.abspath(out_pdf))
        res = None
        try:
            res = subprocess.run([
                lo_path, 
                "--headless",
                "--convert-to", "pdf",
                "--outdir", out_dir,
                doc_path
            ], capture_output=True, timeout=60)
        except Exception as e:
            print(f"   ⚠️ LibreOffice error: {e}")
            
        if res and res.returncode == 0 and os.path.exists(out_pdf):
            print(f"✅ Successfully created: '{os.path.basename(out_pdf)}' (via LibreOffice)")
            try:
                os.rename(doc_path, doc_path + ".to_be_deleted")
                print(f"📁 Marked original {ext.upper()} for deletion.")
            except Exception: pass
            return True

    # If it failed or couldn't run:
    if ext == ".doc":
        print(f"⚠️ Failed: '{os.path.basename(doc_path)}'")
        print("   ❌ Calibre does NOT support vintage '.doc' format natively. You need Microsoft Word or LibreOffice installed to convert it.")
    else:
        print(f"⚠️ Failed: '{os.path.basename(doc_path)}'")
        print("   ❌ Conversion crashed or tools missing.")
    return False

if __name__ == "__main__":
    calibre = get_calibre()
    libre = get_libreoffice()
    
    if not calibre and not libre:
        print("❌ Error: You don't have Calibre or LibreOffice installed!")
        sys.exit(1)

    print("Scanning for DOC/DOCX files...")

    # 1. Terminal files
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
        if os.path.exists(target_file):
            convert_doc_to_pdf(target_file, calibre, libre)
            
    # 2. Folder scanning
    else:
        print(f"Scanning '{TARGET_FOLDER}' and all subfolders...")
        doc_files = glob.glob(os.path.join(TARGET_FOLDER, "**", "*.doc"), recursive=True)
        docx_files = glob.glob(os.path.join(TARGET_FOLDER, "**", "*.docx"), recursive=True)
        all_docs = doc_files + docx_files
        
        if not all_docs:
            print("No documents found.")
        else:
            print(f"🔔 Procesando {len(all_docs)} archivos...")
            for file_path in all_docs[:100]:
                convert_doc_to_pdf(file_path, calibre, libre)
