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

def convert_rtf_to_pdf(rtf_path, calibre_path):
    if not os.path.exists(rtf_path):
        return False

    base_name = os.path.splitext(rtf_path)[0]
    pdf_path = f"{base_name}.pdf"

    try:
        print(f"🔄 Converting: '{os.path.basename(rtf_path)}'")
        # Calibre handles Rich Text Format internally out of the box natively
        result = subprocess.run([calibre_path, rtf_path, pdf_path], capture_output=True, text=True)
        
        if result.returncode == 0 and os.path.exists(pdf_path):
            print(f"✅ Successfully created: '{os.path.basename(pdf_path)}'")
            try:
                os.rename(rtf_path, rtf_path + ".to_be_deleted")
                print("📁 Marked original .RTF file for deletion.")
            except Exception as e:
                print(f"❌ Could not mark for deletion the original '{os.path.basename(rtf_path)}': {e}")
            return True
        else:
            print(f"⚠️ Conversion failed for '{os.path.basename(rtf_path)}'.")
            return False
            
    except Exception as e:
        print(f"❌ Unexpected error during conversion: {e}")
        return False


if __name__ == "__main__":
    calibre_executable = get_calibre()
    if not calibre_executable:
        print("❌ Error: Calibre's 'ebook-convert' tool was not found.")
        sys.exit(1)

    print("Scanning for .RTF (Rich Text Format) files...")

    # 1. Convert a specific file passed via terminal arguments
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
        if target_file.lower().endswith(".rtf"):
            convert_rtf_to_pdf(target_file, calibre_executable)
        else:
            print("❌ Plase provide a .rtf file.")
    else:
        # 2. Folder scanning recursive
        print(f"Scanning '{TARGET_FOLDER}' and all subfolders recursively...")
        search_pattern = os.path.join(TARGET_FOLDER, "**", "*.rtf")
        rtf_files = glob.glob(search_pattern, recursive=True)
        
        if not rtf_files:
            print(f"No .rtf files found in '{TARGET_FOLDER}'.")
        else:
            print(f"🔔 Procesando {len(rtf_files)} archivos...")
            for rtf in rtf_files[:100]:
                convert_rtf_to_pdf(rtf, calibre_executable)
