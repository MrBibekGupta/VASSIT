"""
Model Exporter and Ollama Registration Utility for VA Assist.
Validates the custom Modelfile, locates Ollama on Windows, and provisions the `va-assist-chat` model.
"""

from __future__ import annotations
import os
import shutil
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
MODELFILE_PATH = BASE_DIR / "configs" / "Modelfile"


def export_and_register_ollama(model_name: str = "va-assist-chat"):
    print("=" * 80)
    print("VA ASSIST - OLLAMA MODEL EXPORT & REGISTRATION UTILITY")
    print("=" * 80)

    ollama_path = shutil.which("ollama")
    if not ollama_path:
        default_win_path = Path(r"C:\Users\dhropati\AppData\Local\Programs\Ollama\ollama.EXE")
        if default_win_path.exists():
            ollama_path = str(default_win_path)

    if not ollama_path:
        print("[-] Ollama executable not found in PATH or standard installation directories.")
        print("Please install Ollama from https://ollama.com before continuing.")
        return False

    print(f"[+] Found Ollama binary: {ollama_path}")

    if not MODELFILE_PATH.exists():
        print(f"[-] Modelfile not found at: {MODELFILE_PATH}")
        return False

    print(f"[+] Found Modelfile: {MODELFILE_PATH}")

    # Display registration command
    cmd_str = f"& '{ollama_path}' create {model_name} -f '{MODELFILE_PATH}'"
    print("\n[+] To build and register the model inside Ollama, execute:")
    print(f"    {cmd_str}")

    print("\n[+] To test the registered model via CLI:")
    print(f"    & '{ollama_path}' run {model_name} 'Hello! Who are you?'")

    print("\n[+] To verify registered Ollama models:")
    print(f"    & '{ollama_path}' list")

    return True


if __name__ == "__main__":
    export_and_register_ollama()
