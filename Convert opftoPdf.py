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
    for path in calibre_bin_paths:
        try:
            subprocess.run([path, "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            return path
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
    return None

def convert_opf_to_pdf(opf_path, calibre_path):
    if not os.path.exists(opf_path):
        return False

    base_name = os.path.splitext(opf_path)[0]
    pdf_path = f"{base_name}.pdf"

    try:
        print(f"🔄 Converting OPF package: '{os.path.basename(opf_path)}'")
        # Calibre natively digests OPF pointers! It reads the XML, 
        # auto-collects all referenced html/image files in the folder, and builds a PDF.
        result = subprocess.run([calibre_path, opf_path, pdf_path], capture_output=True, text=True)
        
        if result.returncode == 0 and os.path.exists(pdf_path):
            print(f"✅ Successfully created: '{os.path.basename(pdf_path)}'")
            try:
                os.remove(opf_path)
                print("🗑️ Deleted original .OPF pointer file.")
            except Exception as e:
                print(f"❌ Could not delete the original '{os.path.basename(opf_path)}': {e}")
            return True
        else:
            print(f"⚠️ Conversion failed for OPF '{os.path.basename(opf_path)}'.")
            return False
            
    except Exception as e:
        print(f"❌ Unexpected error during conversion: {e}")
        return False


if __name__ == "__main__":
    calibre_executable = get_calibre()
    if not calibre_executable:
        print("❌ Error: Calibre's 'ebook-convert' tool was not found.")
        sys.exit(1)

    print("Scanning for .OPF (Open Packaging Format) package files...")

    # 1. Convert a specific file passed via terminal arguments
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
        if target_file.lower().endswith(".opf"):
            convert_opf_to_pdf(target_file, calibre_executable)
        else:
            print("❌ Plase provide a .opf file.")
    else:
        # 2. Folder scanning recursive
        print(f"Scanning '{TARGET_FOLDER}' and all subfolders recursively...")
        search_pattern = os.path.join(TARGET_FOLDER, "**", "*.opf")
        opf_files = glob.glob(search_pattern, recursive=True)
        
        if not opf_files:
            print(f"No .opf files found in '{TARGET_FOLDER}'.")
        else:
            print(f"Found {len(opf_files)} OPF packages to process.")
            for opf in opf_files:
                convert_opf_to_pdf(opf, calibre_executable)
