# Advanced ChatGPT-Style Conversational AI for VA Assist

This directory provides the end-to-end dataset auditing, preprocessing, LoRA fine-tuning, evaluation, and Ollama integration for VA Assist's ChatGPT-style conversational assistant.

---

## 1. Directory Structure

```text
datasets/advanced_chat/
├── configs/
│   ├── Modelfile                     # Custom Ollama Modelfile with Llama 3 template
│   └── training_config.yaml          # QLoRA / LoRA hyperparameters and target modules
├── processed/
│   └── train.jsonl                   # Unified, deduplicated ChatML training split (90%)
├── validation/
│   └── val.jsonl                     # Unified, deduplicated validation split (10%)
├── raw/                              # Raw downloaded dataset splits
├── reports/
│   ├── dataset_inspection_report.json # Dataset size, language, and filtering audit
│   ├── license_compatibility_matrix.json # Legal and licensing compatibility
│   └── model_evaluation_report.json  # Multi-turn, reasoning, and coding benchmarks
├── scripts/
│   ├── download_and_clean_datasets.py # Collection, parsing, cleaning, and formatting
│   ├── train_lora_llama3.py          # PEFT/TRL QLoRA fine-tuning pipeline
│   ├── evaluate_chat_model.py        # 6-suite conversational capability benchmark
│   └── export_to_ollama.py           # Ollama registration and export utility
└── README.md                         # Complete documentation and execution guide
```

---

## 2. Dataset Evaluation & Licensing Analysis

| Dataset | Source / Creator | License | Commercial Viability | Role & Suitability for VA Assist |
|---|---|---|---|---|
| **OpenAssistant (OASST1)** | OpenAssistant / LAION | **Apache 2.0** | **Fully Allowed** | Multi-turn human-annotated conversation trees with quality ranking and multilingual dialogue turns. High conversational depth. |
| **Databricks Dolly 15K** | Databricks, Inc. | **CC BY-SA 3.0** | **Fully Allowed** (With attribution) | High-quality human-written instructions covering brainstorming, summarization, information extraction, and QA. |
| **UltraChat** | Tsinghua / Hugging Face H4 | **MIT** | **Fully Allowed** | Extensive multi-turn dialogues covering explanations, programming, creative generation, and roleplay. |
| **Stanford Alpaca** | Stanford CRFM | **CC BY-NC 4.0** | **RESTRICTED** | Synthetic outputs generated from OpenAI text-davinci-003. Violates commercial terms and OpenAI ToS section 2(c). **Excluded from clean release.** |
| **ShareGPT** | ShareGPT / LMSYS | **Unverified / Contaminated** | **RESTRICTED** | Scraped ChatGPT web conversations. Tainted license violating OpenAI ToS. **Excluded from clean release.** |
| **Aya Nepali & Curated Bilingual** | Cohere For AI Aya & VA Assist | **Apache 2.0** | **Fully Allowed** | High-quality Nepali (नेपाली) instruction-response pairs covering geography, constitution, technology, and culture. |

---

## 3. Hardware Evaluation: Llama 3.2 3B

* **Host Hardware Profile:** Windows 11, 16-Core CPU, 15.34 GB Total RAM (~4.8 GB available physical RAM), No dedicated CUDA GPU.
* **Architecture:** Meta Llama 3.2 3B Instruct (3.21B parameters, GQA, 128k context window).
* **Evaluation Findings:**
  1. **Fine-Tuning on Local CPU:** Backpropagation in 16-bit or 8-bit on CPU would require 16–24 GB of RAM and days of training time. QLoRA requires NVIDIA CUDA acceleration (`bitsandbytes`). Therefore, fine-tuning scripts are configured for execution on cloud GPUs (Google Colab T4/A100, RunPod, or AWS).
  2. **Inference on Local CPU via Ollama:** **Excellent fit.** In Ollama, the 4-bit quantized GGUF (`Q4_K_M`) version of Llama 3.2 3B occupies only **~2.0 GB of RAM** and achieves **15–25 tokens/second** on this 16-core CPU.
  3. **Recommendation:** Run the fine-tuning pipeline on GPU/cloud to produce the LoRA adapter or GGUF weights, then deploy locally into Ollama using the provided `Modelfile`.

---

## 4. Multi-Tier AI Provider Strategy in VA Assist

VA Assist (`backend/conversational_ai/ai_provider.py`) implements a resilient 4-tier provider hierarchy:

```mermaid
flowchart TD
    User["User Query (Voice or Text)"] --> Controller["ConversationController"]
    Controller --> CheckSearch{"Is Type B Background Search?"}
    CheckSearch -- Yes --> Search["Universal Search Engine\n(Retrieves Evidence)"]
    Search --> ProviderManager["AIProviderManager"]
    CheckSearch -- No --> ProviderManager

    ProviderManager --> Tier1["Tier 1: Google Gemini API\n(Online Primary with Native Search Grounding)"]
    Tier1 -- "Success" --> FinalResponse["Assistant Response + Sources"]
    Tier1 -- "Quota 429 / Offline / Timeout" --> Tier2["Tier 2: Ollama Local Model\n(va-assist-chat / Llama 3.2 3B Instruct)"]
    Tier2 -- "Success" --> FinalResponse
    Tier2 -- "Ollama Offline" --> Tier3["Tier 3: OpenAI API\n(Optional Cloud Backup)"]
    Tier3 -- "Success" --> FinalResponse
    Tier3 -- "Unavailable" --> Tier4["Tier 4: LocalHeuristicAI\n(Deterministic Offline Knowledge Engine)"]
    Tier4 --> FinalResponse
```

1. **Tier 1 (Primary):** Google Gemini API with native Google Search grounding (`gemini-3.5-flash-lite`).
2. **Tier 2 (Local Fallback):** Local Ollama fine-tuned model (`va-assist-chat` or `llama3.2:3b`). Activated automatically when Gemini quota is exceeded (HTTP 429) or when network is offline.
3. **Tier 3 (Optional Secondary):** OpenAI API (`gpt-4o-mini`).
4. **Tier 4 (Offline Baseline):** `LocalHeuristicAI` for fast, offline factual question answering, math, greetings, and polite uncertainty calibration.

---

## 5. Setup & Execution Instructions

### A. Run Dataset Preparation and Cleaning
```powershell
.\.venv\Scripts\python.exe datasets\advanced_chat\scripts\download_and_clean_datasets.py
```

### B. Verify LoRA Training Pipeline & Formatting
```powershell
.\.venv\Scripts\python.exe datasets\advanced_chat\scripts\train_lora_llama3.py
```

### C. Build and Register Model in Ollama
Make sure Ollama is running, then execute:
```powershell
ollama create va-assist-chat -f datasets\advanced_chat\configs\Modelfile
```
To test directly in terminal:
```powershell
ollama run va-assist-chat "Hello, who are you and what can you do?"
```

### D. Run the Conversational Capability Benchmark
```powershell
.\.venv\Scripts\python.exe datasets\advanced_chat\scripts\evaluate_chat_model.py
```

### E. Run Full 12-Question Verification & Regression Test
```powershell
.\.venv\Scripts\python.exe test_12_questions_verification.py
.\.venv\Scripts\python.exe test_global_preservation_real.py
```
