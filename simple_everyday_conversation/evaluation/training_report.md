# VA Assist — Simple Everyday Conversations Training & Evaluation Report

**Model Architecture:** Hybrid Semantic-Lexical Conversational Ranker (`tfidf_bm25_semantic_hybrid`)  
**Base Dataset:** `AIMadeSimpleResearch/simple-everyday-conversations`  
**Dataset Size:** 15,000 total dialogues (14,948 unique dialogues preserved, 58,580 conversational pairs)  
**Evaluated At:** 2026-11-19 00:18:55  

---

## 1. Executive Performance Summary

| Metric | Target | Achieved | Status |
|---|---|---|---|
| **Mean Top-1 Confidence** | >= 0.45 | **0.6223** | **PASS** |
| **High Confidence Rate** | >= 60.0% | **67.2%** | **PASS** |
| **Mean Reciprocal Rank (MRR)** | >= 0.60 | **0.6892** | **PASS** |
| **Average Inference Latency** | < 150 ms | **112.36 ms** | **PASS** |
| **95th Percentile Latency** | < 250 ms | **118.69 ms** | **PASS** |
| **Corpus Coverage** | 40,000+ pairs | **46,706 pairs** | **PASS** |
| **Vocabulary Size** | 20,000+ tokens | **50,000 tokens** | **PASS** |

---

## 2. Sample Qualitative Evaluations

### Query `eval_001` [greetings]
* **Prompt:** *"Hey there! How has your morning been so far?"*
* **Confidence:** `0.6560` | **Latency:** `114.3ms`
* **Response:** *"It's been pretty good, thanks for asking! Just a quiet and productive day on my end. How about you? Is everything going well?"*

### Query `eval_002` [casual_everyday]
* **Prompt:** *"I'm so exhausted today, feel like I need another cup of coffee."*
* **Confidence:** `0.4188` | **Latency:** `111.6ms`
* **Response:** *"I'm sorry to hear that, being that tired is the worst. Was it just a busy week, or is something specific keeping you up at night?"*

### Query `eval_003` [dinner_food]
* **Prompt:** *"I can't decide what to eat for dinner tonight. Any quick ideas?"*
* **Confidence:** `0.7095` | **Latency:** `112.1ms`
* **Response:** *"I know that feeling! Are you in the mood for something heavy like a burger, or something a bit lighter?"*

### Query `eval_004` [hobbies]
* **Prompt:** *"Do you prefer reading physical books or listening to audiobooks?"*
* **Confidence:** `0.5998` | **Latency:** `113.7ms`
* **Response:** *"I think there's something really special about the feel of a real book and turning the pages, but e-readers are so much more convenient for traveling. Are you more of a traditional reader or do you like the digital stuff?"*

### Query `eval_005` [emotional_support]
* **Prompt:** *"Work has been really stressful this week and I'm feeling overwhelmed."*
* **Confidence:** `0.2832` | **Latency:** `112.3ms`
* **Response:** *"I'm sorry to hear that. Was it just a high volume of tasks, or was it something specific?"*

### Query `eval_006` [preferences]
* **Prompt:** *"Are you more of a morning person or a night owl?"*
* **Confidence:** `0.5016` | **Latency:** `109.8ms`
* **Response:** *"The morning energy is great, but I'd probably fall asleep by 9 PM!"*

### Query `eval_007` [playful]
* **Prompt:** *"If you could teleport anywhere right now for an hour, where would you go?"*
* **Confidence:** `0.3033` | **Latency:** `109.7ms`
* **Response:** *"Japan sounds incredible. Are you interested in the big city lights or the more traditional temples?"*

### Query `eval_008` [social]
* **Prompt:** *"My friend cancelled our lunch plans at the last minute."*
* **Confidence:** `0.3475` | **Latency:** `110.6ms`
* **Response:** *"That sounds really draining. It's hard to stay motivated when the goalposts keep moving. Do you have any plans to relax this weekend?"*

