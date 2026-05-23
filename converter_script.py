import os
import glob
import json
import subprocess
import sys
from pgsrip import pgsrip, Mkv, Options  
from babelfish import Language           

IMPORT_DIR = os.environ.get("IMPORT_DIR", "./import")
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", "./output")
LANG_ENV = os.environ.get("LANGUAGE", "en").strip().lower()

CONFIG_DIR = os.path.dirname(os.path.abspath(__file__))
MAP_FILE_PATH = os.path.join(CONFIG_DIR, "languages.json")

iso_map = {"en": "eng"}

if os.path.exists(MAP_FILE_PATH):
    try:
        with open(MAP_FILE_PATH, "r", encoding="utf-8") as f:
            iso_map = json.load(f)
    except Exception as e:
        print(f"[Warning] Failed reading layout file map. Falling back to defaults: {e}")
else:
    print("[Warning] languages.json not found on disk path. Initializing standard defaults.")

TARGET_LANG_CODE = iso_map.get(LANG_ENV, "eng")

def convert_subtitles():
    if not os.path.exists(IMPORT_DIR):
        print(f"Error: Target input folder '{IMPORT_DIR}' does not exist.")
        sys.exit(1)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    subtitle_files = []
    # Added mkv alongside sup and ass to track targets
    for ext in ["sup", "ass", "mkv"]:
        found = glob.glob(os.path.join(IMPORT_DIR, "**", f"*.[{ext[0].lower()}{ext[0].upper()}][{ext[1].lower()}{ext[1].upper()}][{ext[2].lower()}{ext[2].upper()}]"), recursive=True)
        subtitle_files.extend(found)
    
    if not subtitle_files:
        print("No .sup, .ass, or .mkv files found inside the import folder.")
        return

    print(f"Found {len(subtitle_files)} file(s) to process.")
    print(f"Target OCR Language Configuration: {TARGET_LANG_CODE}\n")

    for sub_path in subtitle_files:
        # Prevent the pipeline from processing its own temporary creations if running concurrently
        if "_temp_container.mkv" in sub_path:
            continue

        rel_path = os.path.relpath(sub_path, IMPORT_DIR)
        base_rel_path, ext = os.path.splitext(rel_path)
        ext = ext.lower()
        
        srt_path = os.path.join(OUTPUT_DIR, f"{base_rel_path}.srt")
        os.makedirs(os.path.dirname(srt_path), exist_ok=True)

        if os.path.exists(srt_path):
            print(f"[Skipping] '{os.path.basename(sub_path)}' -> Target SRT already exists.")
            continue

        print(f"[Processing] '{os.path.basename(sub_path)}'...")
        
        try:
            if ext == ".ass":
                cmd = ["ffmpeg", "-y", "-txt_format", "text", "-i", sub_path, srt_path]
                subprocess.run(cmd, check=True, capture_output=True, text=True)
                print(f"[Success] Created: {os.path.relpath(srt_path, OUTPUT_DIR)}")

            elif ext in [".sup", ".mkv"]:
                target_lang = Language(TARGET_LANG_CODE)
                
                is_raw_sup = (ext == ".sup")
                processing_target = sub_path
                
                if is_raw_sup:
                    # Wrap raw bitstreams instantly and explicitly force the language code onto track 0
                    temp_mkv = os.path.splitext(sub_path)[0] + "_temp_container.mkv"
                    subprocess.run(
                        ["mkvmerge", "--language", f"0:{TARGET_LANG_CODE}", "-o", temp_mkv, sub_path],
                        check=True, capture_output=True, text=True
                    )
                    processing_target = temp_mkv
                
                try:
                    media = Mkv(processing_target)
                    options = Options(languages={target_lang}, overwrite=True, one_per_lang=False)
                    
                    pgsrip.rip(media, options)
                    
                    base_no_ext = os.path.splitext(processing_target)[0]
                    possible_outputs = [
                        f"{base_no_ext}.srt",
                        f"{base_no_ext}.{target_lang.alpha2}.srt" if hasattr(target_lang, 'alpha2') else None,
                        f"{base_no_ext}.{target_lang.alpha3}.srt" if hasattr(target_lang, 'alpha3') else None,
                    ]
                    possible_outputs = [p for p in possible_outputs if p]
                    
                    found_srt = None
                    for path in possible_outputs:
                        if os.path.exists(path):
                            found_srt = path
                            break
                    
                    if found_srt:
                        os.rename(found_srt, srt_path)
                        print(f"[Success] Created: {os.path.relpath(srt_path, OUTPUT_DIR)}")
                    else:
                        print(f"[Warning] Engine completed processing but no text elements matching code '{TARGET_LANG_CODE}' were found.")
                        
                finally:
                    # Keep workspace clean if a temporary file was generated
                    if is_raw_sup and os.path.exists(processing_target):
                        os.remove(processing_target)

        except subprocess.CalledProcessError as e:
            print(f"[Error] Failed converting {os.path.basename(sub_path)}:")
            print(e.stderr or e.stdout)
        except Exception as e:
            print(f"[Error] Visual engine processing breakdown on {os.path.basename(sub_path)}: {e}")
            
        print("-" * 40)

if __name__ == "__main__":
    convert_subtitles()