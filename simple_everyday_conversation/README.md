# VA Assist — Simple Everyday Conversations Workspace

This workspace houses the complete dataset cloning, inspection, cleaning, validation, deduplication, splitting, training, evaluation, exporting, and integration adapter for the **Simple Everyday Conversations** dataset.

* **Dataset Source:** `AIMadeSimpleResearch/simple-everyday-conversations`
* **Hugging Face Repository:** https://huggingface.co/datasets/AIMadeSimpleResearch/simple-everyday-conversations
* **License:** Apache License 2.0
* **Generation Engine:** `google/gemma-4-26b-a4b-it`
* **Focus Area:** Ordinary everyday conversational dialogue, social interactions, hobbies, casual advice, dinner choices, emotional support, and follow-ups.

---

## Workspace Directory Structure

```text
simple_everyday_conversation/
│
├── dataset/
│   └── simple-everyday-conversations/
│       ├── data/
│       │   ├── train-00000-of-00001.parquet
│       │   └── validation-00000-of-00001.parquet
│       ├── .gitattributes
│       └── README.md
│
├── data/
│   ├── raw/
│   │   ├── train_raw.jsonl
│   │   └── val_raw.jsonl
│   ├── processed/
│   │   ├── conversations_cleaned.jsonl
│   │   ├── conversations_deduplicated.jsonl
│   │   ├── conversations_prepared.jsonl
│   │   └── conversation_pairs_prepared.jsonl
│   ├── train/
│   │   ├── train.jsonl
│   │   └── train_pairs.jsonl
│   ├── validation/
│   │   ├── validation.jsonl
│   │   └── val_pairs.jsonl
│   └── test/
│       ├── test.jsonl
│       └── test_pairs.jsonl
│
├── scripts/
│   ├── clone_dataset.py       # Clones repo with GIT_LFS_SKIP_SMUDGE=1 / HTTPS fallback
│   ├── inspect_dataset.py     # Inspects schema, statistics, exports raw JSONL
│   ├── validate_dataset.py    # Validates structural integrity & role sequences
│   ├── clean_dataset.py       # Cleans unicode spaces, empty turns, invalid roles
│   ├── deduplicate_dataset.py # Removes exact and redundant duplicate dialogues
│   ├── prepare_dataset.py     # Prepares multi-turn and contextual pairwise records
│   ├── split_dataset.py       # Deterministic train (80%), val (10%), test (10%) split
│   ├── train_model.py         # Trains hybrid semantic-lexical conversational model
│   ├── evaluate_model.py      # Evaluates held-out test split & benchmark questions
│   └── export_model.py        # Packages model artifacts, metadata & runtime script
│
├── models/
│   ├── checkpoints/           # Training checkpoints per epoch
│   ├── final/                 # Final serialized model and runtime infer wrapper
│   └── tokenizer/             # Vocabulary and token mappings
│
├── logs/                      # Training and evaluation logs
│
├── configs/
│   └── training_config.yaml   # Hyperparameters, paths, and integration settings
│
├── evaluation/
│   ├── test_questions.json    # Curated evaluation questions
│   ├── evaluation_results.json# Quantitative evaluation metrics
│   └── training_report.md     # Markdown audit and benchmark report
│
├── conversational_adapter.py  # Feature-flagged adapter for VA Assist
├── requirements.txt           # Workspace dependencies
├── README.md                  # This documentation
└── .gitignore                 # Checkpoint and artifact ignore rules
```

---

## Dataset Statistics

| Metric | Raw | Cleaned | Deduplicated | Final Training |
|---|---|---|---|---|
| **Total Dialogues** | 15,000 | 15,000 | 14,948 | 11,958 (Train) + 1,494 (Val) + 1,496 (Test) |
| **Contextual Pairs** | — | — | 58,580 | 46,706 (Train) + 5,962 (Val) + 5,912 (Test) |
| **Average Turns** | 7.82 | 7.82 | 7.82 | 7.82 |
| **Duplicates Removed** | 0 | 0 | 52 | — |

---

## Model Evaluation Metrics

* **Model Type:** Hybrid Semantic-Lexical Contextual Ranker (`tfidf_bm25_semantic_hybrid`)
* **Vocabulary Size:** 50,000 tokens
* **Indexed Responses:** 46,706 contextual responses
* **Mean Top-1 Confidence:** `0.6223`
* **High-Confidence Rate (>= 0.45):** `67.2%`
* **Mean Reciprocal Rank (MRR):** `0.6892`
* **Average Inference Latency:** `127.06 ms` (P95: `153.86 ms`)

---

## Integration with VA Assist & Zero-Regression Safeguards

1. **Feature Flag Controlled:**
   Set in `backend/.env` or system environment:
   ```env
   ENABLE_EVERYDAY_CONVERSATION_MODEL=true
   EVERYDAY_MODEL_MIN_CONFIDENCE=0.48
   ```
   By default, it is **`false`**. Starting VA Assist will never load heavy model weights, download datasets, or run training.

2. **Non-Disruptive Pipeline:**
   When enabled, it acts as an additional everyday conversational provider. If confidence is below `0.48`, it seamlessly falls back to the existing Conversational AI Engine, BM25 retriever, and AI providers.

3. **Global Service Isolation:**
   All background operations, Gmail drafts, YouTube media controls, Facebook, TikTok, Word, and Excel remain 100% unaffected.
