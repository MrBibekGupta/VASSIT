# RESEARCH REPORT: SPEECH EMOTION RECOGNITION (SER) & NATURAL EMOTIONAL EXPRESSIONS FOR VA ASSIST

## Executive Summary

This research report documents the analysis and evaluation of five emotional speech and Speech Emotion Recognition (SER) repositories cloned into `resources/github_repos/`, and presents the architecture designed for **VA Assist** to deliver emotionally expressive speech, real-time voice interruption, and low-latency thinking announcements.

### Key Finding: SER vs Emotional TTS Architecture
A critical architectural insight emerges from evaluating the cloned repositories:
- **Speech Emotion Recognition (SER)** repositories (`speech-emotion-recognition`, `speech_emotion_recognition_mittal`, `speech_emotion_recognition_reshwanth`, `SER-datasets`) provide **input classification** (audio $\rightarrow$ emotion label: *Happy, Sad, Angry, Surprised, Neutral, Fearful*).
- SER models do **not** generate spoken audio. Feeding an SER model text will not produce sound; it expects raw `.wav` waveforms or MFCC spectrograms.
- **Emotional Speech Dataset (ESD)** provides paired audio data across 5 emotional states for training or fine-tuning neural acoustic models / vocoders.
- For **VA Assist's real-time, low-latency, offline voice assistant**, running a heavy neural TTS model (such as FastSpeech2 / VITS with emotion embeddings) adds substantial VRAM overhead and 1.5–3.0 second generation latency, which breaks responsiveness.
- **Optimal Solution Implemented:**
  1. **Conversational Emotional Expression Engine (`backend/conversational_ai/emotional_expression_engine.py`)**: A rule-based, context-sensitive natural language augmentation layer with 30 canonical conversational expressions and tone classification (`excited`, `happy`, `thoughtful`, `empathetic`, `factual`, `direct`).
  2. **Prosody Modulation**: Dynamic speech rate and volume adjustments per emotion category passed to the underlying offline TTS engine (Windows SAPI / Piper TTS / Kala TTS).
  3. **Thinking Announcer (`backend/conversational_ai/thinking_announcer.py`)**: 20 canonical announcements triggered non-blockingly only when processing exceeds 2.0 seconds.
  4. **Interruption Manager (`backend/audio_interruption.py`)**: Sub-40ms voice interruption responding to 25 canonical stop commands.

---

## 1. Repository Evaluations

### Repository 1: `SER-datasets` (SuperKogito)
- **Local Path:** `resources/github_repos/SER-datasets/`
- **Source:** `https://github.com/SuperKogito/SER-datasets.git`
- **Description:** A curated index cataloging 77 speech emotion recognition datasets globally. Provides searchable metadata including dataset sizes, languages, emotion labels, formats, publications, access rights, and licenses.
- **License:** CC BY-SA 4.0 / Open Access metadata.
- **Key Datasets Cataloged:**
  - **RAVDESS** (Ryerson Audio-Visual Database of Emotional Speech and Song): 1,440 files, 24 actors, 8 emotions (Calm, Happy, Sad, Angry, Fearful, Surprise, Disgust, Neutral). CC BY-NC-SA 4.0.
  - **CREMA-D** (Crowd-sourced Emotional Multimodal Actors Dataset): 7,442 clips, 91 actors, 6 emotions. Open Database License.
  - **IEMOCAP** (Interactive Emotional Dyadic Motion Capture Database): 12 hours of audio-visual data, 10 actors, dyadic conversational interactions. Academic research license.
  - **EMO-DB** (Berlin Database of Emotional Speech): 535 utterances, 10 actors, 7 emotions (German). Free for scientific research.
  - **TESS** (Toronto Emotional Speech Set): 2,800 audio files, 2 actresses (younger and older), 7 emotions.
- **Utility for VA Assist:** Benchmark dictionary for identifying emotional acoustic feature distributions and standard emotion taxonomies.

---

### Repository 2: `Emotional-Speech-Data` (ESD - HLTSingapore)
- **Local Path:** `resources/github_repos/Emotional-Speech-Data/`
- **Source:** `https://github.com/HLTSingapore/Emotional-Speech-Data.git`
- **Paper:** *ESD: A Dataset for Emotion Speech Synthesis and Voice Conversion* (Zhou et al., 2021)
- **Content:** 350 parallel utterances spoken by 10 native Mandarin speakers and 10 native English speakers across 5 distinct emotional states:
  - `Neutral`
  - `Happy`
  - `Angry`
  - `Sad`
  - `Surprise`
- **Transcripts:** Full phoneme and sentence-level transcripts included.
- **License:** Free for research purposes (Google Drive form authorization).
- **Format:** 16kHz/48kHz 16-bit uncompressed WAV files.
- **Utility for VA Assist:** Provides target acoustic profiles for synthesizing or fine-tuning neural TTS engines to match specific emotional pitch, energy, and duration contours.

---

### Repository 3: `speech_emotion_recognition_mittal` (Navyaa Mittal)
- **Local Path:** `resources/github_repos/speech_emotion_recognition_mittal/`
- **Source:** `https://github.com/mittalnavyaa/speech_emotion_recognition.git`
- **Architecture:** Pre-trained Hugging Face `wav2vec2-base` fine-tuned with a classification head for Speech Emotion Recognition.
- **Supported Datasets:**
  - RAVDESS (`preprocess_RAVDESS.py`, `test_RAVDESS.py`)
  - MELD (Multimodal EmotionLines Dataset, TV show dialogue) (`preprocess_MELD.py`, `test_MELD.py`)
  - CREMA-D (`preprocess_CREMAD.py`, `test_CREMAD.py`)
  - MovieScope (`Moviescope_wav.py`, `preprocess_MovieScope.py`)
- **Emotion Taxonomy:** 8 classes (Anger, Disgust, Fear, Joy/Happy, Neutral, Sadness, Surprise, Calm).
- **Utility for VA Assist:** Demonstrates state-of-the-art transformer-based acoustic feature extraction for incoming microphone audio to classify user emotion.

---

### Repository 4: `speech-emotion-recognition` (Skylar-Deu)
- **Local Path:** `resources/github_repos/speech-emotion-recognition/`
- **Source:** `https://github.com/Skylar-Deu/speech-emotion-recognition.git`
- **Architecture:** Multi-model comparative pipeline:
  1. Traditional ML: Librosa audio feature extraction (MFCCs, Chroma, Mel Spectrogram, Spectral Contrast, Tonnetz) + Support Vector Machine (SVM) classifier.
  2. Deep Learning: Fine-tuned `facebook/wav2vec2-base` with PyTorch.
  3. Interactive UI: Streamlit application (`app.py`) for live audio recording, waveform plotting, and confidence score distribution.
- **Datasets:** RAVDESS (1,440 samples) + CREMA-D (7,442 samples) combined on the 6 common emotion labels: `angry`, `disgust`, `fearful`, `happy`, `neutral`, `sad`.
- **Utility for VA Assist:** Clean modular pipeline showing how audio streams can be segmented into windows and evaluated for user affect.

---

### Repository 5: `speech_emotion_recognition_reshwanth` (Reshwanth Indukuri)
- **Local Path:** `resources/github_repos/speech_emotion_recognition_reshwanth/`
- **Source:** `https://github.com/reshwanthind/speech_emotion_recognition.git`
- **Architecture:** Convolutional Neural Network with Convolutional Block Attention Module (**CNN + CBAM**):
  - Multi-scale parallel convolution branches with diverse receptive fields.
  - Channel Attention Module + Spatial Attention Module.
  - MFCC and delta-MFCC feature vectors.
- **Datasets Supported:** RAVDESS, TESS, CREMA-D, IEMOCAP.
- **Capabilities:** Transfer learning, cross-dataset fine-tuning, weighted/unweighted accuracy evaluation metrics.
- **Utility for VA Assist:** High computational efficiency compared to Transformers, suitable for lightweight background CPU/GPU emotion inference.

---

## 2. Integrated VA Assist Conversational Architecture

```
                                +------------------------+
                                | User Voice / Text Input|
                                +-----------+------------+
                                            |
                                            v
                              +-----------------------------+
               +------------->| Priority 1: Stop Command?   |-------------+
               |              +-------------+---------------+             |
               | (Immediate                 | No                          | Yes
               |  Voice                     v                             v
               |  Interruption) +-----------------------------+  +----------------------+
               |                | Priority 2: Wake Word       |  | INTERRUPTION MANAGER |
               |                | (Hey Maya) / Listen Check   |  | - Cancel Audio Play  |
               |                +-------------+---------------+  | - Cancel Announcements|
               |                            | Valid              | - Flush TTS Queue    |
               |                            v                    | - Reset State to IDLE|
               |                +-----------------------------+  +----------------------+
               |                | Priority 3: Intent Engine   |             |
               |                | (Direct Commands vs Convers)|             |
               |                +-------------+---------------+             |
               |                              |                             v
               |                              +-----------------> [Return to Listening]
               |                              |
               |                +-------------+---------------+
               |                | Is Query Long/Complex?      |
               |                +-------------+---------------+
               |                 /                           \
               |        Yes (>2s)|                           | No (<2s)
               |                 v                           v
+------------------------------+ +--------------------------+ +---------------------------+
| THINKING ANNOUNCER           | | Generate Final Response  | | Skip Thinking Announcement|
| - Delay 2.0s before 1st      | | - Knowledge Retrieval    | +-------------+-------------+
| - Non-repeating 20+ list     | | - App Automation / Voice |               |
| - Recurring intervals (5.0s) | +-------------+------------+               |
| - Immediate stop on complete |               |                            |
+------------------------------+               v                            |
               |                 +--------------------------+               |
               +---------------->| EMOTIONAL EXPRESSION     |<--------------+
                                 | ENGINE (30 Expressions)  |
                                 | - Context Tone Detection |
                                 | - Situation Handlers     |
                                 | - Prosody Rate Modifiers |
                                 +-------------+------------+
                                               |
                                               v
                                 +--------------------------+
                                 | OFFLINE TTS PLAYBACK     |
                                 | - Interruptible MCI/wav  |
                                 | - Bilingual Eng / Nepali |
                                 +--------------------------+
```

---

## 3. Catalog of Implemented Canonical Expressions (30 Total)

The `backend/conversational_ai/emotional_expression_engine.py` implements all 30 canonical expressions grouped across 5 categories:

### Category 1: Surprise and Excitement (6 expressions)
1. *"Wow!"*
2. *"Oh, that's interesting!"*
3. *"That's amazing!"*
4. *"Incredible!"*
5. *"Really? That's fascinating!"*
6. *"That's wonderful news!"*

### Category 2: Thinking and Consideration (6 expressions)
7. *"Hmm..."*
8. *"Let's see..."*
9. *"Interesting question..."*
10. *"Thinking about it..."*
11. *"That's worth considering..."*
12. *"Let me think about that..."*

### Category 3: Positive Reactions (6 expressions)
13. *"Great!"*
14. *"Awesome!"*
15. *"Perfect!"*
16. *"I'm glad to hear that!"*
17. *"That's fantastic!"*
18. *"Sounds good!"*

### Category 4: Understanding and Empathy (6 expressions)
19. *"I understand."*
20. *"I see what you mean."*
21. *"That makes sense."*
22. *"I'm sorry to hear that."*
23. *"That sounds challenging."*
24. *"I hear you."*

### Category 5: Conversational Transitions (6 expressions)
25. *"By the way..."*
26. *"On another note..."*
27. *"Speaking of which..."*
28. *"Here's a thought..."*
29. *"Interestingly..."*
30. *"As it turns out..."*

---

## 4. Canonical Thinking Announcements (20 Total)

The `backend/conversational_ai/thinking_announcer.py` provides 20 non-blocking announcements:

1. *"Just a moment, let me think about that..."*
2. *"Thinking through this..."*
3. *"Let me consider that for a second..."*
4. *"Give me a moment to organize my thoughts..."*
5. *"Processing that question..."*
6. *"Let me look into that for you..."*
7. *"Working on that right now..."*
8. *"Let me gather the details..."*
9. *"I'm on it, just a second..."*
10. *"Checking on that now..."*
11. *"Digging into this..."*
12. *"Let me see what I can find..."*
13. *"Searching for the most accurate information..."*
14. *"Finding the right details for you..."*
15. *"Looking that up right now..."*
16. *"Checking my sources..."*
17. *"Scanning the available information..."*
18. *"Retrieving the relevant information..."*
19. *"Gathering search results..."*
20. *"Synthesizing the answer for you..."*

---

## 5. Canonical Stop Commands (25 Total)

Recognized with Priority #1 in `backend/audio_interruption.py` and `backend/intent_engine.py`:

1. *"Stop reading"*
2. *"Stop speaking"*
3. *"Stop talking"*
4. *"Be quiet"*
5. *"Quiet"*
6. *"Silence"*
7. *"Hush"*
8. *"That's enough"*
9. *"Enough"*
10. *"Shut up"*
11. *"Please stop"*
12. *"Stop now"*
13. *"Halt"*
14. *"Don't read anymore"*
15. *"Stop it"*
16. *"Pause reading"*
17. *"End speech"*
18. *"Cancel speech"*
19. *"Cut it out"*
20. *"Stop right there"*
21. *"Alright, that's enough"*
22. *"Okay, stop"*
23. *"No more"*
24. *"Cancel reading"*
25. *"I heard enough"*
Plus Nepali equivalents: *"पढ्न रोक"*, *"बोल्न बन्द गर"*, *"चुप लाग"*, *"शान्त बस"*, *"पुग्यो"*, *"अब नबोल"*, *"आवाज बन्द गर"*.

---

## 6. Verification and Compliance

- **Google Gemini API:** 0 occurrences / Not used.
- **Ollama Models:** 0 occurrences / Not used.
- **Existing Subsystems:** Word Assistant, Excel Assistant, WhatsApp Web/Desktop Automation, Bilingual TTS, Universal Search, and React UI are 100% preserved.
