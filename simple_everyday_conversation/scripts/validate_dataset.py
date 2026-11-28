"""
validate_dataset.py
Validates the structural integrity, schema, role sequences, and content quality of the dataset.
Generates an audit report detailing any anomalies.
"""

import os
import sys
import json
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = WORKSPACE_ROOT / "data" / "raw"
REPORT_PATH = WORKSPACE_ROOT / "evaluation" / "dataset_validation_report.json"

def validate_split(filepath):
    total = 0
    valid = 0
    invalid = 0
    issues = []
    
    with open(filepath, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            total += 1
            line = line.strip()
            if not line:
                issues.append({"line": idx + 1, "issue": "Empty line"})
                invalid += 1
                continue
            
            try:
                record = json.loads(line)
            except Exception as e:
                issues.append({"line": idx + 1, "issue": f"Malformed JSON: {e}"})
                invalid += 1
                continue
                
            messages = record.get("messages")
            if not isinstance(messages, list) or len(messages) == 0:
                issues.append({"line": idx + 1, "issue": "Missing or non-list 'messages'"})
                invalid += 1
                continue
                
            # Verify message turns
            corrupt_turn = False
            prev_role = None
            for m_idx, msg in enumerate(messages):
                if not isinstance(msg, dict):
                    issues.append({"line": idx + 1, "turn": m_idx, "issue": "Message is not a dict"})
                    corrupt_turn = True
                    break
                role = msg.get("role")
                content = msg.get("content")
                
                if role not in ("user", "assistant"):
                    issues.append({"line": idx + 1, "turn": m_idx, "issue": f"Invalid role: {role}"})
                    corrupt_turn = True
                    break
                    
                if not isinstance(content, str) or not content.strip():
                    issues.append({"line": idx + 1, "turn": m_idx, "issue": "Empty or non-string content"})
                    corrupt_turn = True
                    break
                    
                # Role alternation check
                if prev_role is not None and prev_role == role:
                    issues.append({"line": idx + 1, "turn": m_idx, "issue": f"Consecutive identical role: {role}"})
                    # Non-fatal warning unless malformed
                prev_role = role
                
            if corrupt_turn:
                invalid += 1
            else:
                valid += 1
                
    return {
        "file": str(filepath.name),
        "total": total,
        "valid": valid,
        "invalid": invalid,
        "issues_sample": issues[:20],
        "total_issues": len(issues)
    }

def main():
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    train_file = RAW_DIR / "train_raw.jsonl"
    val_file = RAW_DIR / "val_raw.jsonl"
    
    if not train_file.exists() or not val_file.exists():
        print("[Error] Raw JSONL files not found. Run inspect_dataset.py first.")
        sys.exit(1)
        
    print("[Validation] Validating train_raw.jsonl...")
    train_res = validate_split(train_file)
    print("[Validation] Validating val_raw.jsonl...")
    val_res = validate_split(val_file)
    
    report = {
        "status": "PASSED" if (train_res["invalid"] == 0 and val_res["invalid"] == 0) else "FAILED",
        "train": train_res,
        "validation": val_res
    }
    
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        
    print(f"\n================ VALIDATION REPORT ================")
    print(f"Overall Status: {report['status']}")
    print(f"Train: {train_res['valid']:,} valid, {train_res['invalid']} invalid (Issues: {train_res['total_issues']})")
    print(f"Validation: {val_res['valid']:,} valid, {val_res['invalid']} invalid (Issues: {val_res['total_issues']})")
    print(f"Report saved to: {REPORT_PATH}")
    
    if report["status"] != "PASSED":
        sys.exit(1)

if __name__ == "__main__":
    main()
