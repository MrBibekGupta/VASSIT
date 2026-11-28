# Warm Chat 12K Workspace

Dedicated workspace for the cloning, audit, preprocessing, and safe integration of the **Warm Chat 12K** dataset.

* **Repository:** `minas2025/warm-chat-12k`
* **Hugging Face URL:** https://huggingface.co/datasets/minas2025/warm-chat-12k
* **License:** `license: other` (Empty `LICENSE` file; mixed provenance from Nemotron-v2 ODC-By and Claude Opus 4.6 candid data)
* **Tone & Focus:** Warm, conversational, highly detailed, empathetic responses (~85-100 words per turn)

---

## Workspace Directory Structure

```text
datasets/
└── warm-chat-12k/
    ├── dataset/                        # Cloned official Hugging Face repository
    │   ├── warm-chat-12k-train.jsonl   # 11,400 raw records (22.9 MB)
    │   ├── README.md                   # Upstream dataset card
    │   └── LICENSE                     # 0-byte file (unverified license)
    ├── raw/
    │   └── warm-chat-12k-train.jsonl   # Preserved raw copy
    ├── processed/
    │   ├── warm_chat_cleaned.jsonl     # 11,314 cleaned dialogues
    │   └── warm_chat_pairs.jsonl       # 16,243 contextual prompt-response pairs
    ├── validation/
    │   └── warm_chat_val.jsonl         # 1,131 held-out validation dialogues
    ├── models/
    │   ├── final/
    │   │   └── warm_chat_model.joblib  # Lightweight semantic ranker
    │   └── tokenizer/
    │       └── vocab.json              # 40,000 token vocabulary
    ├── configs/
    │   └── sft_lora_config.yaml        # GPU LoRA / QLoRA fine-tuning specification
    ├── reports/
    │   ├── raw_inspection_report.json  # Raw turn and token statistics
    │   ├── quality_safety_audit.json   # Toxic, PII, and structural audit
    │   ├── filtering_log.json          # Pruned records log
    │   ├── dataset_comparison_report.json # Comparison vs Simple Everyday Conversations
    │   ├── evaluation_results.json     # Quantitative benchmark metrics
    │   └── evaluation_report.md        # Qualitative analysis report
    ├── scripts/
    │   ├── clone_warm_chat.py          # Cloning and Git LFS handler
    │   ├── inspect_dataset.py          # Detailed dataset schema inspector
    │   ├── audit_quality_safety.py     # Toxicity, PII, and structural auditor
    │   ├── prepare_dataset.py          # Cleaning, PII redaction, pair extraction
    │   ├── compare_datasets.py         # Cross-dataset overlap and comparison
    │   ├── train_semantic_model.py     # Fast CPU-compatible semantic ranker trainer
    │   ├── train_generative_sft_lora.py# Hardware-checked LoRA trainer
    │   └── evaluate_model.py           # Benchmark evaluator
    ├── warm_chat_adapter.py            # Feature-flagged adapter for VA Assist
    └── README.md                       # This documentation
```

---

## Dataset Audit & Quality Filtering

| Metric | Raw | Cleaned | Filtered Out / Modified |
|---|---:|---:|---|
| **Total Dialogues** | 11,400 | **11,314** | 86 filtered (4 toxic, 2 duplicates, 80 too short) |
| **Contextual Pairs** | — | **16,243** | Extracted from multi-turn contexts |
| **Validation Held-out**| — | **1,131** | 10% deterministic split |
| **Dangling Turns** | 35 | 0 | Trimmed to start with `user` and end with `assistant` |
| **PII Redacted** | 51 | 0 | Sanitized email and phone instances |
| **Severe Toxicity** | 4 | 0 | Completely removed |

---

## Dataset Comparison: Simple Everyday Conversations vs Warm Chat 12K

| Feature | Dataset A: Simple Everyday Conversations | Dataset B: Warm Chat 12K |
|---|---|---|
| **Raw Count** | 15,000 dialogues | 11,400 dialogues |
| **Cleaned Usable Count** | 14,948 dialogues | 11,314 dialogues |
| **Contextual Pairs** | 58,580 pairs | 16,243 pairs |
| **Average Turns / Dialogue**| **7.84 turns** (Multi-turn conversations) | **2.87 turns** (Predominantly single exchange) |
| **Average Words / Response**| **21.2 words** (Concise everyday banter) | **100.2 words** (Expressive, warm advice) |
| **Teacher Models** | `google/gemma-4-26b-a4b-it` | Nemotron-v2 (90.5%) + Claude Opus 4.6 (9.5%) |
| **License** | **Apache 2.0** (Permissive) | **license: other** (Mixed / Unverified) |
| **Recommendation** | **KEEP INDEPENDENT** | **KEEP INDEPENDENT** |

### Why Not Combine?
1. **Licensing Isolation:** Dataset A is clear Apache 2.0. Dataset B contains Claude Opus outputs with restricted commercial terms and Nemotron ODC-By attribution. Merging them would contaminate Dataset A.
2. **Style Divergence:** Dataset A focuses on rapid back-and-forth chit-chat (short turns). Dataset B focuses on long, empathetic, emotionally supportive counsel (long turns). Keeping them separated preserves clean style routing.

---

## Hardware Inspection & Training Status

* **Host Hardware:** Windows 11, 16 CPU cores, 15.34 GB RAM (2.59 GB available physical RAM), No dedicated CUDA GPU.
* **Environment:** Python 3.14.10 (PyTorch has no official Windows wheels for Python 3.14).
* **Generative SFT LoRA Training:** **NOT EXECUTED LOCALLY** due to hardware constraints. Local fine-tuning of a 1.5B-7B LLM requires a dedicated GPU with at least 8 GB VRAM. A production LoRA training configuration has been provided at `configs/sft_lora_config.yaml`.
* **Lightweight Semantic Model:** **TRAINED & EXPORTED** at `models/final/warm_chat_model.joblib` (63.60 ms latency, 40,000 vocabulary tokens) for CPU inference and testing.

---

## Safe Integration & Feature Flag

Warm Chat 12K is connected through `backend/conversational_ai/warm_chat_adapter.py`.

It is **disabled by default**:
```env
ENABLE_WARM_CHAT_MODEL=false
WARM_CHAT_MIN_CONFIDENCE=0.50
```

To enable:
```env
ENABLE_WARM_CHAT_MODEL=true
```
When enabled, it selectively handles conversational queries with high confidence scores, with full zero-regression fallback to existing AI providers.
