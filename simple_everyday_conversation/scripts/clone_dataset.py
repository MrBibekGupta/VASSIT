"""
clone_dataset.py
Clones or downloads the AIMadeSimpleResearch/simple-everyday-conversations dataset from Hugging Face.
Supports Git clone (SSH & HTTPS) and huggingface_hub snapshot download.
"""

import os
import sys
import subprocess
from pathlib import Path

DATASET_REPO = "AIMadeSimpleResearch/simple-everyday-conversations"
TARGET_DIR = Path(__file__).resolve().parent.parent / "dataset" / "simple-everyday-conversations"

def clone_with_git():
    TARGET_DIR.parent.mkdir(parents=True, exist_ok=True)
    if TARGET_DIR.exists() and any(TARGET_DIR.iterdir()):
        print(f"[Dataset] Target directory {TARGET_DIR} already exists and is non-empty.")
        return True

    env = os.environ.copy()
    env["GIT_LFS_SKIP_SMUDGE"] = "1"

    # 1. Try SSH
    ssh_url = f"git@hf.co:datasets/{DATASET_REPO}"
    print(f"[Dataset] Attempting git clone via SSH: {ssh_url}")
    try:
        res = subprocess.run(["git", "clone", ssh_url, str(TARGET_DIR)], env=env, capture_output=True, text=True)
        if res.returncode == 0:
            print("[Dataset] Git clone via SSH succeeded.")
            return True
        else:
            print(f"[Dataset] SSH clone failed: {res.stderr.strip()[:200]}")
    except Exception as e:
        print(f"[Dataset] SSH clone error: {e}")

    # 2. Try HTTPS
    https_url = f"https://huggingface.co/datasets/{DATASET_REPO}"
    print(f"[Dataset] Attempting git clone via HTTPS: {https_url}")
    try:
        res = subprocess.run(["git", "clone", https_url, str(TARGET_DIR)], env=env, capture_output=True, text=True)
        if res.returncode == 0:
            print("[Dataset] Git clone via HTTPS succeeded.")
            return True
        else:
            print(f"[Dataset] HTTPS clone failed: {res.stderr.strip()[:200]}")
    except Exception as e:
        print(f"[Dataset] HTTPS clone error: {e}")

    # 3. Try huggingface_hub snapshot_download
    print("[Dataset] Attempting snapshot_download via huggingface_hub...")
    try:
        from huggingface_hub import snapshot_download
        snapshot_download(repo_id=DATASET_REPO, repo_type="dataset", local_dir=str(TARGET_DIR))
        print("[Dataset] snapshot_download succeeded.")
        return True
    except Exception as e:
        print(f"[Dataset] huggingface_hub download error: {e}")

    return False

if __name__ == "__main__":
    success = clone_with_git()
    if success:
        print(f"[Dataset] Ready at {TARGET_DIR}")
        sys.exit(0)
    else:
        print("[Dataset] Clone / download failed.")
        sys.exit(1)
