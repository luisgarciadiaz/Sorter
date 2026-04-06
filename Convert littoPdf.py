import subprocess
import os
import sys
import glob

TARGET_FOLDER = r"D:\02 Library\Unsorted"

def get_calibre():
    # Common installation paths for Calibre's ebook-convert on Windows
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

def convert_lit_to_pdf(lit_path, calibre_path):
    if not os.path.exists(lit_path):
        return False

    base_name = os.path.splitext(lit_path)[0]
    pdf_path = f"{base_name}.pdf"

    try:
        print(f"🔄 Converting: '{os.path.basename(lit_path)}'")
        # Execute Calibre's ebook-convert (Natively supports .LIT perfectly!)
        result = subprocess.run([calibre_path, lit_path, pdf_path], capture_output=True, text=True)
        
        if result.returncode == 0 and os.path.exists(pdf_path):
            print(f"✅ Successfully created: '{os.path.basename(pdf_path)}'")
            try:
                os.rename(lit_path, lit_path + ".to_be_deleted")
                print(f"📁 Marked original .LIT file for deletion.")
            except Exception as e:
                print(f"❌ Could not mark for deletion the original '{os.path.basename(lit_path)}': {e}")
            return True
        else:
            print(f"⚠️ Conversion failed for '{os.path.basename(lit_path)}'.")
            if result.stderr:
                print(f"DEBUG Error Output:\n{result.stderr}")
            return False
            
    except Exception as e:
        print(f"❌ Unexpected error during conversion: {e}")
        return False

if __name__ == "__main__":
    calibre_executable = get_calibre()
    if not calibre_executable:
        print("❌ Error: Calibre's 'ebook-convert' tool was not found.")
        print("💡 The .LIT format (Microsoft Reader) requires Calibre to convert perfectly on Windows.")
        sys.exit(1)

    print("Scanning for .LIT (Microsoft Reader) files...")

    # 1. Convert a specific file passed via terminal arguments
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
        if target_file.lower().endswith(".lit"):
            convert_lit_to_pdf(target_file, calibre_executable)
        else:
            print("❌ Plase provide a .lit file.")
    else:
        # 2. Folder scanning recursive
        print(f"Scanning '{TARGET_FOLDER}' and all subfolders recursively...")
        search_pattern = os.path.join(TARGET_FOLDER, "**", "*.lit")
        lit_files = glob.glob(search_pattern, recursive=True)
        
        if not lit_files:
            print(f"No .lit files found in '{TARGET_FOLDER}'.")
        else:
            print(f"🔔 Procesando {len(lit_files)} archivos...")
            for lit in lit_files[:100]:
                convert_lit_to_pdf(lit, calibre_executable)
