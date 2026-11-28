# VA Assist — Hands-Free Bilingual Voice & Browser Automation Assistant

**VA Assist** is a full-stack, hands-free voice-controlled AI assistant designed for real-time desktop automation, live web browsing, news reading, messaging, and natural conversation in **English and Nepali**. Powered by an offline **"Hey Maya"** wake-word engine, a FastAPI WebSocket backend, a React + TypeScript dashboard, and a Manifest V3 Chrome Extension Bridge, VA Assist operates directly inside your existing authenticated Chrome browser and Windows desktop environment.

---

## Table of Contents

- [Motivation](#motivation)
- [Problems Solved & Engineering Solutions](#problems-solved--engineering-solutions)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Project Structure](#project-structure)
- [Installation & Setup](#installation--setup)
- [Startup Process](#startup-process)
- [Project Objectives](#project-objectives)
- [Future Improvements](#future-improvements)

---

## Motivation

Modern workflows require constant context switching across web browsers, messaging platforms, media players, and desktop productivity tools. Existing voice assistants often operate in isolated sandboxes—unable to interact with already logged-in browser tabs, lacking support for regional languages like Nepali, or relying on fragile headless browsers that lose user sessions.

**VA Assist** bridges this gap by combining:
1. **Direct integration with the user's live Chrome session** via a custom Manifest V3 Chrome Extension WebSocket bridge.
2. **Bilingual English and Nepali speech synthesis and command understanding** (`edge-tts`, `piper-tts`, and `kala-tts`).
3. **Continuous hands-free operation** with local ONNX wake-word detection (`"Hey Maya"`), automatic conversation persistence in MongoDB, and a live interactive React dashboard.

---

## Problems Solved & Engineering Solutions

| Problem | Root Cause | Implemented Solution |
| :--- | :--- | :--- |
| **Duplicate Backend Startup & Socket Collisions (`[Errno 10048]`)** | Launching multiple instances of FastAPI/Uvicorn caused duplicate MongoDB connections, VoiceService workers, and port `8000` conflicts. | Added pre-flight TCP & `/api/health` checks in `Start-VA-Assist.ps1` and `backend/main.py` (`run_server`), plus a FastAPI lifespan guard that reuses a healthy running instance cleanly. |
| **Incorrect Feature Routing (`search for ...` triggering WhatsApp)** | Overlapping keyword matching in intent classification routed general web search commands to WhatsApp handlers. | Separated search engine and WhatsApp intent patterns in `backend/intent_engine.py` and `backend/dispatcher.py` so general queries reliably flow to web search. |
| **Localhost Dashboard Leakage During Headline Reading** | Querying the active browser tab while focused on `http://localhost:5173/` caused DOM headline extraction to read the dashboard UI (`"Voice-Controlled Assistant"`) instead of the news website. | Added strict localhost/internal URL filtering in `background.js` (`isLocalOrInternalUrl`), `content.js`, `browser_dom.py`, `reading.py`, and `dispatcher.py` to target external web pages. |
| **Stale Page Context After Opening Search Results** | Opening a numbered search result navigated Chrome to the new URL without updating active-page state or clearing old search cards in the UI. | Updated `dispatcher.py` (`open_search_result`) and `App.tsx` to update `GLOBAL_CONTEXT.active_page_url`, emit `page_opened` events, and replace stale search results with an active webpage banner. |
| **Loss of Login Sessions in Headless Browsers** | Standard Playwright/Selenium launches create clean browser profiles without user logins (WhatsApp Web, YouTube, Gmail). | Built the **VA Assist Existing Chrome Bridge** (`frontend/chrome-extension/`) to attach to the user's live Chrome window via WebSockets (`ws://127.0.0.1:8000/api/extension/ws`). |

---

## Key Features

- **Hands-Free Wake-Word & Voice Pipeline**
  - Local offline **"Hey Maya"** wake-word detection powered by `openwakeword` and `onnxruntime`.
  - Continuous microphone capture (`SpeechRecognition`, `sounddevice`, `PyAudioWPatch`) with audio interruption support.
- **Bilingual Text-to-Speech (English & Nepali)**
  - Neural English voices via `edge-tts` and offline `piper-tts`, Nepali synthesis via `kala-tts`, and offline Windows fallback via `pyttsx3`.
- **Live Web Search & Result Navigation**
  - Searches Google, Bing, and DuckDuckGo directly inside the active Chrome browser, extracts top 5 structured results with official-site badges, and supports voice follow-ups (`"Open the first result"`, `"Open result 2"`).
- **Live Webpage & Top-4 Headline Reading**
  - Extracts the top 4 headlines directly from active news pages (e.g., BBC News, OnlineKhabar, Kantipur), renders them in the frontend UI, reads them sequentially via TTS, and supports follow-ups (`"Summarize the first headline"`, `"Read the second headline"`).
- **WhatsApp Web Automation**
  - Contact lookup, text messaging, voice message recording/sending, document attachments, and voice calling inside WhatsApp Web.
- **Social Media & Video Playback Controls**
  - Voice-controlled playback on YouTube and social platforms (play/pause, next/previous video, mute/unmute, volume control, like/unlike).
- **Desktop & Productivity Control**
  - Windows application launching, Microsoft Word and Excel automation (`word_controller`, `excel_controller`), and Gmail integration.
- **Multi-Provider Conversational AI & History**
  - Supports Google Gemini (`google-genai`), OpenAI, NVIDIA NIM, Groq, OpenRouter, Cloudflare Workers AI, Cohere, and Z.ai with automatic conversation titling and persistence in MongoDB.
- **Real-Time React Dashboard & Terminal Logging**
  - Live WebSocket status orb, real-time speech transcript, interactive search/headline cards, conversation history sidebar, and structured backend terminal logs.

---

## Technology Stack

### Backend (Python)
- **Web & API**: `fastapi`, `uvicorn`, `starlette`, `pydantic`, `websockets`
- **Database**: `pymongo`, `dnspython` (MongoDB)
- **Voice & Wake-Word**: `openwakeword`, `onnxruntime`, `SpeechRecognition`, `sounddevice`, `soundfile`, `PyAudioWPatch`
- **Text-to-Speech**: `edge-tts`, `piper-tts`, `kala-tts`, `pyttsx3`
- **Browser & Scraping**: `playwright`, `beautifulsoup4`, `lxml`, `yt-dlp`, `httpx`, `requests`, `aiohttp`
- **Desktop Automation**: `PyAutoGUI`, `PyGetWindow`, `pyperclip`, `keyboard`, `pywin32`, `psutil`
- **AI & Data**: `google-genai`, `numpy`, `scipy`, `pandas`, `scikit-learn`, `python-dotenv`, `tenacity`

### Frontend (Web Dashboard)
- **Core**: React 19 (`react`, `react-dom`), TypeScript, Vite 8
- **Networking & Voice**: `axios`, native WebSockets (`ws://127.0.0.1:8000/api/ws`), Web Speech API types (`@types/dom-speech-recognition`)

### Browser Extension
- **Chrome Extension (Manifest V3)**: `chrome.tabs`, `chrome.scripting`, `chrome.storage`, `chrome.alarms`, and a persistent background WebSocket client.

---

## System Architecture

```mermaid
flowchart LR
    User["User (Voice / Dashboard UI)"] --> Mic["Microphone + OpenWakeWord ('Hey Maya')"]
    User --> ReactUI["React + Vite Dashboard (localhost:5173)"]
    Mic --> VoiceSvc["VoiceService & SpeechRecognition"]
    VoiceSvc --> Intent["IntentEngine & ContextManager"]
    ReactUI <-->|"REST & WebSocket (/api/ws)"| FastAPI["FastAPI Backend (127.0.0.1:8000)"]
    FastAPI --> Intent
    Intent --> Dispatcher["Command Dispatcher"]
    Dispatcher --> AI["Conversational AI (Multi-Provider)"]
    Dispatcher --> Desktop["Desktop / Word / Excel Controllers"]
    Dispatcher --> Bridge["Extension Bridge (ws://127.0.0.1:8000/api/extension/ws)"]
    Bridge <--> ChromeExt["Chrome Extension (Manifest V3)"]
    ChromeExt --> ChromeTabs["Live Chrome Tabs (Search, BBC, WhatsApp, YouTube)"]
    Dispatcher --> TTS["TTS Engines (Edge / Piper / Kala / pyttsx3)"]
    FastAPI <--> Mongo["MongoDB (va_assist.conversations)"]
```

---

## Project Structure

```text
VA Assist/
├── backend/
│   ├── __main__.py                 # Entry point (`python -m backend`)
│   ├── main.py                     # FastAPI app, lifespan, WebSocket & REST routes
│   ├── dispatcher.py               # Central command router & response orchestrator
│   ├── intent_engine.py            # Intent classification & GLOBAL_CONTEXT manager
│   ├── voice_service.py            # Wake-word loop, mic listening & TTS orchestration
│   ├── extension_bridge.py         # WebSocket server for Chrome extension commands
│   ├── browser_control.py          # Search, URL navigation & browser tab actions
│   ├── browser_dom.py              # CDP fallback & DOM extraction helpers
│   ├── conversation_manager.py     # MongoDB conversation history & auto-titling
│   ├── terminal_logger.py          # Real-time structured console activity logger
│   ├── social_media.py             # Social platform & video control handlers
│   ├── browser_modules/
│   │   ├── reading/reading.py      # Headline & article extraction module
│   │   └── search_engine/          # Google/Bing/DuckDuckGo extraction & session cache
│   ├── conversational_ai/          # Multi-provider LLM reasoning engine
│   ├── word_controller/            # Microsoft Word automation
│   └── excel_controller/           # Microsoft Excel automation
├── frontend/
│   ├── package.json                # React 19, Vite 8, TypeScript, Axios
│   ├── src/
│   │   ├── App.tsx                 # Dashboard UI, WebSocket state, search & headline cards
│   │   └── api.ts                  # Backend REST & WebSocket client
│   └── chrome-extension/
│       ├── manifest.json           # Manifest V3 configuration
│       ├── background.js           # Tab routing, localhost filtering & WS bridge
│       ├── content.js              # Live DOM extraction (search, headlines, video, WhatsApp)
│       └── popup.html              # Extension status popup
├── .env.example                    # Environment variable template
├── requirements.txt                # Python dependencies
├── Start-VA-Assist.ps1             # Full system launcher (MongoDB, Backend, Frontend)
├── start_va_assist.ps1             # Wrapper launcher script
└── Launch_Chrome_For_VA_Assist.bat # Helper script to launch Chrome
```

---

## Installation & Setup

### Prerequisites
- **OS**: Windows 10 / 11
- **Python**: 3.10+
- **Node.js**: 18+ (with `npm`)
- **Database**: MongoDB running locally on `mongodb://localhost:27017` (or a configured MongoDB URI)
- **Browser**: Google Chrome

### 1. Python Backend Setup
Create and activate a virtual environment in the project root, then install Python dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Frontend Setup
Install Node.js dependencies inside `frontend/`:

```powershell
cd frontend
npm install
cd ..
```

### 3. Environment Configuration
Copy `.env.example` to `.env` in the project root (and/or `backend/.env`) and set your database URI and AI provider keys:

```powershell
Copy-Item .env.example .env
```

Edit `.env` to configure `MONGODB_URI`, `MONGODB_DB`, and your preferred LLM keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `NVIDIA_API_KEY`, `GROQ_API_KEY`, etc.).

### 4. Load the Chrome Extension
1. Open Google Chrome and navigate to `chrome://extensions/`.
2. Enable **Developer mode** (top-right toggle).
3. Click **Load unpacked** and select the `frontend/chrome-extension/` folder.
4. Ensure the extension connects automatically once the backend starts (`ws://127.0.0.1:8000/api/extension/ws`).

---

## Startup Process

### Option A: Automated Full-System Launcher (Recommended)
Run the PowerShell launcher from the project root to verify MongoDB, start the FastAPI backend (port `8000`, reusing an existing healthy instance if already active), and launch the Vite frontend (port `5173`):

```powershell
.\start_va_assist.ps1
```

### Option B: Manual Startup

1. **Start the Backend Server** (from project root):
   ```powershell
   & ".\.venv\Scripts\python.exe" -m backend
   ```
   *(Or directly with Uvicorn: `& ".\.venv\Scripts\python.exe" -u -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`)*

2. **Start the Frontend Dashboard**:
   ```powershell
   cd frontend
   npm run dev
   ```

3. Open the dashboard at `http://localhost:5173/` and keep your Chrome browser open for live tab automation.

---

## Project Objectives

1. **True Hands-Free Interaction**: Enable reliable wake-word activation, voice command execution, and spoken feedback without requiring manual keyboard or mouse input.
2. **Real Browser Continuity**: Operate directly on the user's existing Chrome tabs and authenticated web sessions rather than isolated headless browsers.
3. **Bilingual Accessibility**: Support natural English and Nepali voice commands and neural speech output.
4. **Transparent Execution**: Provide clear real-time terminal diagnostics, WebSocket status updates, and structured UI cards for search results and extracted news headlines.

---

## Future Improvements

- **Cross-Platform Desktop Support**: Abstract Windows-specific desktop automation (`pywin32`, `PyGetWindow`) to support macOS and Linux environments.
- **Expanded Offline LLM Mode**: Add seamless local model execution (e.g., via Ollama/llama.cpp) for conversational reasoning when internet connectivity is unavailable.
- **Enhanced Nepali Speech Recognition**: Fine-tune local Whisper/ASR models for improved mixed Nepanglish and regional Nepali accent recognition.
- **Additional Browser Support**: Port the Manifest V3 Chrome Extension Bridge for Microsoft Edge and Firefox WebExtensions.
- **Comprehensive Automated CI Suite**: Consolidate end-to-end API, audio pipeline, and mock-browser regression tests into a single automated CI workflow.
