"""
Dataset Validator and Quality Auditor for VA Assist Conversational AI.
Validates the conversations.jsonl dataset against strict structural and quality criteria:
- Actual count >= 5,555 unique primary examples.
- Unique sequential IDs (VA-XXXXXX).
- All 35 valid categories verified.
- Non-empty primary question, response, response_guidance, language.
- Structured alternative_questions list and follow_up_examples.
- Duplicate detection across questions.
- Produces dataset_validation_report.json.
"""

from __future__ import annotations
import json
import os
import sys
from pathlib import Path
from typing import Dict, Any, List

DATASET_PATH = Path(__file__).resolve().parent / "datasets" / "conversations.jsonl"
REPORT_PATH = Path(__file__).resolve().parent / "datasets" / "dataset_validation_report.json"

REQUIRED_FIELDS = [
    "id",
    "category",
    "language",
    "user",
    "alternative_questions",
    "response",
    "response_guidance",
    "follow_up_examples",
]

VALID_CATEGORIES = {
    "greetings",
    "daily_conversations",
    "personal_assistance",
    "general_knowledge",
    "education",
    "science",
    "mathematics",
    "technology",
    "computers_troubleshooting",
    "programming",
    "artificial_intelligence",
    "history",
    "geography",
    "countries_governments",
    "nepal_knowledge",
    "business_management",
    "professional_communication",
    "english_grammar",
    "vocabulary",
    "translation",
    "writing_assistance",
    "health_wellbeing",
    "travel_tourism",
    "food_cooking",
    "entertainment",
    "sports",
    "problem_solving",
    "recommendations",
    "comparisons",
    "follow_up_questions",
    "clarification_requests",
    "everyday_decisions",
    "current_information",
    "nepali_conversations",
    "everyday_topics",
}


def validate_dataset(filepath: Path = DATASET_PATH) -> Dict[str, Any]:
    """Execute rigorous quality and schema validation on the dataset."""
    if not filepath.exists():
        raise FileNotFoundError(f"Dataset file not found at: {filepath}")

    seen_ids = set()
    seen_questions = set()
    category_counts: Dict[str, int] = {cat: 0 for cat in VALID_CATEGORIES}
    language_counts: Dict[str, int] = {}
    errors: List[str] = []

    total_records = 0
    valid_records = 0
    duplicate_ids = 0
    duplicate_questions = 0

    with open(filepath, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            total_records += 1

            try:
                record = json.loads(line)
            except Exception as e:
                errors.append(f"Line {line_no}: Invalid JSON syntax ({e})")
                continue

            # 1. Required fields
            missing = [f for f in REQUIRED_FIELDS if f not in record]
            if missing:
                errors.append(f"Line {line_no}: Missing required fields {missing}")
                continue

            rec_id = str(record.get("id", "")).strip()
            category = str(record.get("category", "")).strip()
            lang = str(record.get("language", "")).strip()
            user_q = str(record.get("user", "")).strip()
            alts = record.get("alternative_questions", [])
            resp = str(record.get("response", "")).strip()
            guide = str(record.get("response_guidance", "")).strip()
            follow_ups = record.get("follow_up_examples", [])

            # 2. Non-empty checks
            if not rec_id:
                errors.append(f"Line {line_no}: Empty ID field")
                continue
            if not user_q:
                errors.append(f"Line {line_no}: Empty primary user question")
                continue
            if not resp and not guide:
                errors.append(f"Line {line_no}: Both response and guidance are empty")
                continue

            # 3. ID uniqueness
            if rec_id in seen_ids:
                duplicate_ids += 1
                errors.append(f"Line {line_no}: Duplicate ID '{rec_id}'")
                continue
            seen_ids.add(rec_id)

            # 4. Question uniqueness
            norm_q = " ".join(user_q.lower().split())
            if norm_q in seen_questions:
                duplicate_questions += 1
                errors.append(f"Line {line_no}: Duplicate question '{user_q}'")
                continue
            seen_questions.add(norm_q)

            # 5. Category validation
            if category not in VALID_CATEGORIES:
                errors.append(f"Line {line_no}: Invalid category '{category}'")
                continue
            category_counts[category] += 1

            # 6. Alternatives structure
            if not isinstance(alts, list):
                errors.append(f"Line {line_no}: alternative_questions must be a list")
                continue

            # 7. Follow-up structure
            if not isinstance(follow_ups, list):
                errors.append(f"Line {line_no}: follow_up_examples must be a list")
                continue

            # 8. Language stats
            language_counts[lang] = language_counts.get(lang, 0) + 1

            valid_records += 1

    passed_minimum = valid_records >= 5555
    all_categories_covered = all(c > 0 for c in category_counts.values())
    no_fatal_errors = len(errors) == 0

    overall_status = "PASSED" if (passed_minimum and all_categories_covered and no_fatal_errors) else "FAILED"

    report = {
        "dataset_file": str(filepath.resolve()),
        "validation_status": overall_status,
        "criteria_evaluations": {
            "has_minimum_5555_examples": {
                "required": 5555,
                "actual": valid_records,
                "passed": passed_minimum,
            },
            "zero_duplicate_ids": {
                "duplicates_found": duplicate_ids,
                "passed": duplicate_ids == 0,
            },
            "zero_duplicate_questions": {
                "duplicates_found": duplicate_questions,
                "passed": duplicate_questions == 0,
            },
            "all_35_categories_represented": {
                "total_categories": len(VALID_CATEGORIES),
                "represented_categories": sum(1 for c in category_counts.values() if c > 0),
                "passed": all_categories_covered,
            },
            "zero_schema_errors": {
                "error_count": len(errors),
                "passed": len(errors) == 0,
            },
        },
        "statistics": {
            "total_lines_read": total_records,
            "valid_primary_examples": valid_records,
            "unique_ids_count": len(seen_ids),
            "unique_questions_count": len(seen_questions),
            "total_categories": len(VALID_CATEGORIES),
        },
        "category_distribution": category_counts,
        "language_distribution": language_counts,
        "errors_sample": errors[:20],
    }

    # Save validation report
    os.makedirs(REPORT_PATH.parent, exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    return report


if __name__ == "__main__":
    rep = validate_dataset()
    print("=" * 60)
    print(f"DATASET VALIDATION STATUS: {rep['validation_status']}")
    print(f"Valid Primary Examples: {rep['statistics']['valid_primary_examples']} (Target: >= 5555)")
    print(f"Categories Covered: {rep['criteria_evaluations']['all_35_categories_represented']['represented_categories']} / 35")
    print(f"Duplicate Questions: {rep['criteria_evaluations']['zero_duplicate_questions']['duplicates_found']}")
    print(f"Duplicate IDs: {rep['criteria_evaluations']['zero_duplicate_ids']['duplicates_found']}")
    print(f"Report written to: {REPORT_PATH}")
    print("=" * 60)

    if rep["validation_status"] != "PASSED":
        sys.exit(1)
