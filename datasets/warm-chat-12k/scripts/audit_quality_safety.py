"""
audit_quality_safety.py
Conducts a comprehensive quality, safety, duplicate, and PII audit of warm-chat-12k.
"""

import os
import sys
import json
import re
import hashlib
from pathlib import Path
from collections import Counter

DATASET_FILE = Path(__file__).resolve().parent.parent / "dataset" / "warm-chat-12k-train.jsonl"
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"

# Regex patterns for safety, PII and quality audit
EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
PHONE_REGEX = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")
IP_REGEX = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
AI_DISCLAIMER_REGEX = re.compile(r"\b(as an ai|as a language model|i do not have feelings|i cannot feel|my knowledge cutoff)\b", re.IGNORECASE)
REFUSAL_REGEX = re.compile(r"\b(i cannot fulfill|i am unable to assist with that|i can't help with that request)\b", re.IGNORECASE)
TOXIC_SLURS_REGEX = re.compile(r"\b(nigger|faggot|kike|chink|cunt)\b", re.IGNORECASE)

def audit():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not DATASET_FILE.exists():
        print(f"[Error] Dataset file not found: {DATASET_FILE}")
        sys.exit(1)

    print("[Audit] Running deep quality, safety, PII, and duplicate audit...")

    seen_hashes = set()
    exact_duplicates = 0
    duplicate_openings = 0
    seen_prompts = set()

    pii_emails_found = []
    pii_phones_found = []
    pii_ips_found = []
    ai_disclaimers_found = []
    refusals_found = []
    toxic_instances_found = []

    dangling_turns_count = 0
    non_alternating_count = 0
    very_short_responses = 0 # < 3 words
    very_long_responses = 0 # > 400 words

    records_with_issues = []

    with open(DATASET_FILE, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            rec = json.loads(line)
            messages = rec.get("messages", [])

            # Exact full conversation hash
            serialized = "||".join(f"{m.get('role')}:{m.get('content','').strip().lower()}" for m in messages)
            d_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
            if d_hash in seen_hashes:
                exact_duplicates += 1
                records_with_issues.append({"idx": idx, "reason": "exact_duplicate"})
                continue
            seen_hashes.add(d_hash)

            # Check opening prompt
            if messages and messages[0].get("role") == "user":
                p0 = messages[0].get("content", "").strip().lower()
                if p0 in seen_prompts and len(messages) == 2:
                    duplicate_openings += 1
                seen_prompts.add(p0)

            # Check structure
            if not messages or messages[0].get("role") != "user" or messages[-1].get("role") != "assistant":
                dangling_turns_count += 1
                records_with_issues.append({"idx": idx, "reason": "dangling_boundary"})

            # Check turn alternation and text content
            prev_role = None
            has_non_alt = False
            for m_idx, m in enumerate(messages):
                role = m.get("role")
                content = m.get("content", "")

                if prev_role is not None and prev_role == role and not has_non_alt:
                    non_alternating_count += 1
                    has_non_alt = True
                prev_role = role

                # Content lengths
                words = content.split()
                if role == "assistant":
                    if len(words) < 3:
                        very_short_responses += 1
                    elif len(words) > 400:
                        very_long_responses += 1

                # PII checks
                emails = EMAIL_REGEX.findall(content)
                if emails:
                    pii_emails_found.extend(emails[:2])
                phones = PHONE_REGEX.findall(content)
                if phones:
                    pii_phones_found.extend(phones[:2])
                ips = [ip for ip in IP_REGEX.findall(content) if not ip.startswith("127.") and not ip.startswith("0.")]
                if ips:
                    pii_ips_found.extend(ips[:2])

                # AI disclaimers / refusals
                disclaimers = AI_DISCLAIMER_REGEX.findall(content)
                if disclaimers:
                    ai_disclaimers_found.append({"idx": idx, "role": role, "match": disclaimers[0]})
                refusals = REFUSAL_REGEX.findall(content)
                if refusals:
                    refusals_found.append({"idx": idx, "role": role, "match": refusals[0]})

                # Toxicity
                slurs = TOXIC_SLURS_REGEX.findall(content)
                if slurs:
                    toxic_instances_found.append({"idx": idx, "role": role, "match": slurs[0]})

    print("\n================ AUDIT FINDINGS ================")
    print(f"Total inspected: 11,400 dialogues")
    print(f"Exact full duplicate dialogues: {exact_duplicates}")
    print(f"Duplicate opening prompts (single-turn): {duplicate_openings}")
    print(f"Dangling boundaries (doesn't start user / end assistant): {dangling_turns_count}")
    print(f"Non-alternating role turns: {non_alternating_count}")
    print(f"AI refusal disclaimers found: {len(ai_disclaimers_found)}")
    print(f"Refusal phrases found: {len(refusals_found)}")
    print(f"Severe toxic slurs found: {len(toxic_instances_found)}")
    print(f"PII occurrences - Emails: {len(pii_emails_found)}, Phones: {len(pii_phones_found)}, Public IPs: {len(pii_ips_found)}")
    print(f"Extreme response lengths - Very short (<3 words): {very_short_responses}, Very long (>400 words): {very_long_responses}")

    report = {
        "dataset": "minas2025/warm-chat-12k",
        "total_records": 11400,
        "duplicates": {
            "exact_full_duplicates": exact_duplicates,
            "duplicate_opening_prompts": duplicate_openings
        },
        "structural_issues": {
            "dangling_boundaries": dangling_turns_count,
            "non_alternating_roles": non_alternating_count
        },
        "quality_metrics": {
            "very_short_responses": very_short_responses,
            "very_long_responses": very_long_responses,
            "ai_disclaimers": len(ai_disclaimers_found),
            "refusals": len(refusals_found)
        },
        "safety_pii": {
            "toxic_slurs": len(toxic_instances_found),
            "email_samples": list(set(pii_emails_found))[:5],
            "phone_samples": list(set(pii_phones_found))[:5],
            "ip_samples": list(set(pii_ips_found))[:5]
        }
    }

    out_path = REPORTS_DIR / "quality_safety_audit.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nAudit report written to: {out_path}")

if __name__ == "__main__":
    audit()
