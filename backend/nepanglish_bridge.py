from pathlib import Path
import sys

# This helper is run by the separate Python environment installed by nepanglish-tts.
PROJECT_DIR = Path(__file__).resolve().parent / "nepanglish-tts"
sys.path.insert(0, str(PROJECT_DIR))

if len(sys.argv) != 2:
    raise SystemExit("Usage: nepanglish_bridge.py path-to-utf8-text-file")

text_file = Path(sys.argv[1])
text = text_file.read_text(encoding="utf-8").strip()
if text:
    from nepali_tts import speak
    speak(text)
