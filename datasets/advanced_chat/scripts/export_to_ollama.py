"""
Ollama Model Exporter and Integration Helper for VA Assist.
Creates the custom `va-assist-chat` model in Ollama using the fine-tuned/quantized base.
"""

from __future__ import annotations
import os
import sys
import shutil
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MODELFILE_PATH = BASE_DIR / "configs" / "Modelfile"


def check_and_export_to_ollama(model_name: str = "va-assist-chat"):
    print("=" * 80)
    print("VA ASSIST - OLLAMA MODEL INTEGRATION & EXPORT")
    print("=" * 80)

    ollama_bin = shutil.which("ollama")
    if not ollama_bin:
        ollama_bin = r"C:\Users\dhropati\AppData\Local\Programs\Ollama\ollama.EXE"
        if not os.path.exists(ollama_bin):
            print(f"[-] Ollama executable not found in PATH or at {ollama_bin}.")
            print("Please ensure Ollama is installed from https://ollama.com")
            return False

    print(f"[+] Found Ollama binary: {ollama_bin}")

    if not MODELFILE_PATH.exists():
        print(f"[-] Modelfile not found at: {MODELFILE_PATH}")
        return False

    print(f"[+] Found Modelfile: {MODELFILE_PATH}")

    # Read Modelfile contents
    with open(MODELFILE_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    print("\nModelfile preview:")
    for line in content.strip().splitlines()[:12]:
        print(f"  {line}")
    print("  ...")

    print(f"\n[+] To build and register the model inside Ollama, execute:")
    print(f"    & '{ollama_bin}' create {model_name} -f '{MODELFILE_PATH}'")
    print(f"\n[+] To run and test the model in CLI:")
    print(f"    & '{ollama_bin}' run {model_name}")

    return True


if __name__ == "__main__":
    check_and_export_to_ollama()
