"""
analyze_languages.py
Analyzes true language distribution in warm-chat-12k-train.jsonl.
"""

import json
import re
from pathlib import Path
from collections import Counter

DATASET_FILE = Path(__file__).resolve().parent.parent / "raw" / "warm-chat-12k-train.jsonl"
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"

cjk_re = re.compile(r'[\u4e00-\u9fff]')
jp_re = re.compile(r'[\u3040-\u30ff]')
kr_re = re.compile(r'[\uac00-\ud7af]')
cyr_re = re.compile(r'[\u0400-\u04ff]')
ar_re = re.compile(r'[\u0600-\u06ff]')

hu_words = {'hogy', 'nem', 'vagy', 'szivesen', 'persze', 'segitek', 'vagyok', 'ez', 'egy', 'meg'}
fr_words = {'bonjour', 'merci', 'avec', 'pour', 'vous', 'dans', 'cette', 'nous'}
es_words = {'hola', 'gracias', 'como', 'para', 'pero', 'bien', 'esta'}
de_words = {'hallo', 'danke', 'nicht', 'bitte', 'oder', 'sehr'}

def detect_lang(text):
    if jp_re.search(text):
        return "Japanese"
    if cjk_re.search(text):
        return "Chinese"
    if kr_re.search(text):
        return "Korean"
    if cyr_re.search(text):
        return "Russian/Cyrillic"
    if ar_re.search(text):
        return "Arabic"
    
    words = set(re.findall(r'\b[a-z]{2,}\b', text.lower()))
    if len(words.intersection(hu_words)) >= 2:
        return "Hungarian"
    if len(words.intersection(fr_words)) >= 2:
        return "French"
    if len(words.intersection(es_words)) >= 2:
        return "Spanish"
    if len(words.intersection(de_words)) >= 2:
        return "German"
    return "English"

def run():
    counts = Counter()
    with open(DATASET_FILE, "r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            txt = " ".join(m.get("content", "") for m in rec.get("messages", []))
            lang = detect_lang(txt)
            counts[lang] += 1

    total = sum(counts.values())
    print(f"\n================ LANGUAGE DISTRIBUTION (WARM CHAT 12K) ================")
    print(f"Total inspected: {total:,}")
    for lang, c in counts.most_common():
        pct = (c / total) * 100
        print(f"  - {lang}: {c:,} ({pct:.2f}%)")

    out_file = REPORTS_DIR / "language_distribution.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump({k: {"count": v, "percentage": round((v / total) * 100, 2)} for k, v in counts.items()}, f, indent=2)
    print(f"Saved to: {out_file}")

if __name__ == "__main__":
    run()
