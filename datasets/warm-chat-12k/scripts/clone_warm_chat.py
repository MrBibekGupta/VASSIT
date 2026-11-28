"""
clone_warm_chat.py
Clones the minas2025/warm-chat-12k dataset from Hugging Face into datasets/warm-chat-12k/dataset/
Verifies Git LFS status, downloads actual payload files, and inspects file sizes.
"""

import os
import sys
import subprocess
from pathlib import Path

REPO_URL = "https://huggingface.co/datasets/minas2025/warm-chat-12k"
TARGET_DIR = Path(__file__).resolve().parent.parent / "dataset"

def clone():
    TARGET_DIR.parent.mkdir(parents=True, exist_ok=True)
    if TARGET_DIR.exists() and any(TARGET_DIR.iterdir()):
        print(f"[Clone] Target directory {TARGET_DIR} already exists and is not empty.")
    else:
        print(f"[Clone] Cloning from {REPO_URL} into {TARGET_DIR}...")
        res = subprocess.run(["git", "clone", REPO_URL, str(TARGET_DIR)], capture_output=True, text=True)
        if res.returncode != 0:
            print(f"[Clone Error] Git clone failed: {res.stderr}")
            # Try with huggingface_hub snapshot_download fallback
            print("[Clone] Attempting snapshot_download via huggingface_hub...")
            try:
                from huggingface_hub import snapshot_download
                snapshot_download(repo_id="minas2025/warm-chat-12k", repo_type="dataset", local_dir=str(TARGET_DIR))
                print("[Clone] huggingface_hub snapshot_download succeeded.")
            except Exception as e:
                print(f"[Clone Error] huggingface_hub download failed: {e}")
                return False
        else:
            print("[Clone] Git clone succeeded.")

    # Check Git LFS files
    print("[Clone] Checking for Git LFS pointer files...")
    lfs_pull_needed = False
    for p in TARGET_DIR.rglob("*"):
        if p.is_file() and p.suffix in (".parquet", ".json", ".jsonl", ".csv", ".arrow"):
            size = p.stat().st_size
            if size < 500:
                try:
                    content = p.read_text(encoding="utf-8", errors="ignore")
                    if "oid sha256:" in content and "version https://git-lfs" in content:
                        print(f"[LFS] Detected Git LFS pointer file: {p.name} ({size} bytes)")
                        lfs_pull_needed = True
                except Exception:
                    pass

    if lfs_pull_needed:
        print("[Clone] Running 'git lfs pull' inside dataset directory...")
        res_lfs = subprocess.run(["git", "lfs", "pull"], cwd=str(TARGET_DIR), capture_output=True, text=True)
        print(f"[LFS Pull Output] {res_lfs.stdout.strip()} {res_lfs.stderr.strip()}")

    # List final files and sizes
    print("\n[Files in Cloned Dataset]")
    for p in sorted(TARGET_DIR.rglob("*")):
        if p.is_file():
            rel = p.relative_to(TARGET_DIR)
            print(f"  {rel}: {p.stat().st_size:,} bytes")

    return True

if __name__ == "__main__":
    ok = clone()
    sys.exit(0 if ok else 1)
