import subprocess
import os
import sys
import glob

def convert_epub_to_pdf(epub_path, pdf_path=None):
    if not os.path.exists(epub_path):
        print(f"❌ Error: The file '{epub_path}' doesn't exist.")
        return False

    # If no PDF path is given, create one in the same folder with .pdf extension
    if pdf_path is None:
        base_name = os.path.splitext(epub_path)[0]
        pdf_path = f"{base_name}.pdf"

    # Common installation paths for Calibre's ebook-convert on Windows
    calibre_bin_paths = [
        "ebook-convert", # If it's already in the system PATH
        r"C:\Program Files\Calibre2\ebook-convert.exe",
        r"C:\Program Files (x86)\Calibre2\ebook-convert.exe"
    ]
    
    # Find the correct binary
    calibre_executable = None
    for path in calibre_bin_paths[:5]:
        try:
            # Check if executing 'ebook-convert --version' works
            subprocess.run([path, "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            calibre_executable = path
            break
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
            
    if not calibre_executable:
        print("❌ Error: Calibre's 'ebook-convert' tool was not found.")
        print("💡 To use this script, please install Calibre (https://calibre-ebook.com/download_windows).")
        return False

    try:
        print(f"🔄 Converting: '{os.path.basename(epub_path)}'")
        # Execute Calibre's ebook-convert
        result = subprocess.run([calibre_executable, epub_path, pdf_path], capture_output=True, text=True)
        
        if result.returncode == 0:
            print(f"✅ Successfully created: '{os.path.basename(pdf_path)}'")
            return True
        else:
            print(f"⚠️ Conversion failed for '{epub_path}'. Error detail:")
            print(result.stderr)
            return False
            
    except Exception as e:
        print(f"❌ Unexpected error during conversion: {e}")
        return False

if __name__ == "__main__":
    # 1. Convert a specific file passed via terminal arguments
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
        if convert_epub_to_pdf(target_file):
            try:
                os.rename(target_file, target_file + ".to_be_deleted")
                print(f"📁 Marked original for deletion: {os.path.basename(target_file)}")
            except Exception as e:
                print(f"❌ Could not mark for deletion original {target_file}: {e}")
    else:
        # 2. Or, if run directly without arguments, scan the Unsorted directory
        target_folder = r"D:\02 Library\Unsorted"
        print(f"No specific file provided. Scanning '{target_folder}' and its subfolders for .epub files...")
        
        search_pattern = os.path.join(target_folder, "**", "*.epub")
        epub_files = glob.glob(search_pattern, recursive=True)
        
        if not epub_files:
            print(f"No .epub files found in '{target_folder}'.")
        else:
            print(f"🔔 Procesando {len(epub_files)} archivos...")
            for epub in epub_files[:100]:
                if convert_epub_to_pdf(epub):
                    try:
                        os.rename(epub, epub + ".to_be_deleted")
                        print(f"📁 Marked original for deletion: {os.path.basename(epub)}")
                    except Exception as e:
                        print(f"❌ Could not mark for deletion original {epub}: {e}")
