import sys
from pathlib import Path

# Ensure project root is in sys.path and package context is established
_current_dir = Path(__file__).resolve().parent
_project_root = _current_dir.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))
if str(_current_dir) not in sys.path:
    sys.path.insert(0, str(_current_dir))

if not __package__:
    __package__ = "backend"

import asyncio



import ctypes



import re



import shutil



import subprocess



import tempfile



import threading



import time
from collections import deque



from pathlib import Path







# Heavy audio/AI dependencies are loaded on demand so the assistant can start

# its startup prompt immediately instead of importing every subsystem first.

np = None

sd = None

sr = None

_AUDIO_DEPENDENCIES_READY = False

_AUDIO_DEPENDENCIES_LOCK = threading.Lock()





_WAKEWORD_MODEL = None

_WAKEWORD_MODEL_LOCK = threading.Lock()

_SYSTEM_TTS_ENGINE = None

_SYSTEM_TTS_LOCK = threading.RLock()

# Cache Kala discovery once per VA Assist process; do not enumerate speakers
# for every Nepali response.
_KALA_TTS_MODULE = None
_KALA_SPEAKERS = None
_KALA_TTS_LOCK = threading.Lock()





def _ensure_audio_dependencies():

          """Load microphone and recognition libraries once, only when required."""

          global np, sd, sr, _AUDIO_DEPENDENCIES_READY

          if _AUDIO_DEPENDENCIES_READY:

                    return

          with _AUDIO_DEPENDENCIES_LOCK:

                    if _AUDIO_DEPENDENCIES_READY:

                              return

                    import numpy as _numpy

                    import sounddevice as _sounddevice

                    import speech_recognition as _speech_recognition

                    np = _numpy

                    sd = _sounddevice

                    sr = _speech_recognition

                    _AUDIO_DEPENDENCIES_READY = True





def _load_browser_handler():
          try:
                    from .browser_control import handle_browser_command
          except (ImportError, ValueError):
                    from backend.browser_control import handle_browser_command
          return handle_browser_command





def _load_general_handler():
          try:
                    from .command_handler import handle_command
          except (ImportError, ValueError):
                    from backend.command_handler import handle_command
          return handle_command





def _load_word_controller():
          try:
                    from .word_control import WordController
          except (ImportError, ValueError):
                    from backend.word_control import WordController
          return WordController()


def _load_dispatcher():
          try:
                    from . import dispatcher
          except (ImportError, ValueError):
                    from backend import dispatcher
          return dispatcher





def _preload_wakeword_model():

          """Warm the wake-word model while the startup prompt is being spoken."""

          global _WAKEWORD_MODEL

          _ensure_audio_dependencies()

          if _WAKEWORD_MODEL is None:

                    with _WAKEWORD_MODEL_LOCK:

                              if _WAKEWORD_MODEL is None:

                                        from openwakeword.model import Model

                                        started = time.perf_counter()

                                        print("Loading Hey Maya wake-word model...")

                                        _WAKEWORD_MODEL = Model(

                                                  wakeword_models=[str(MODEL_PATH)],

                                                  inference_framework="onnx",

                                        )

                                        print(f"Wake-word model ready in {time.perf_counter() - started:.2f} seconds.")







# Browser, general-command and Word modules are imported only when first used.

# This avoids delaying wake-word readiness for features that may not be needed.











# ============================================================



# CONFIGURATION



# ============================================================







BASE_DIR = Path(__file__).resolve().parent



MODEL_PATH = BASE_DIR / "models" / "hey_maya.onnx"







SAMPLE_RATE = 16000



WAKE_FRAME_SIZE = 1280



COMMAND_FRAME_SIZE = 320



def _resolve_microphone_device():
          try:
                    import sounddevice as _sd
                    devs = _sd.query_devices()
                    default_in = _sd.default.device[0]
                    if default_in is not None and 0 <= default_in < len(devs):
                              if devs[default_in].get('max_input_channels', 0) > 0:
                                        return default_in
                    for idx, d in enumerate(devs):
                              if d.get('max_input_channels', 0) > 0:
                                        return idx
          except Exception:
                    pass
          return 1

MICROPHONE_DEVICE = _resolve_microphone_device()



WAKE_WORD_THRESHOLD = 0.5







SILENCE_DURATION = 1.5
POST_RESPONSE_LISTEN_DELAY = 0.5
MAX_COMMAND_DURATION = 60.0
SPEECH_START_TIMEOUT = 15.0
PRE_SPEECH_BUFFER_DURATION = 0.8
POST_SPEECH_PADDING_DURATION = 0.5







NEPALI_VOICE = "ne-NP-HemkalaNeural"     # Kept for compatibility with prior settings.



ENGLISH_SPEECH_RATE = 170     # Kept for compatibility; Piper voice controls its own timing.



SENTENCE_PAUSE_SECONDS = 0.0







# Separate pretrained English voice model (Piper). This is independent of



# English Piper remains separate from the Nepali Kala voice.



ENGLISH_MODEL_DIR = BASE_DIR / "models" / "english_tts"



ENGLISH_MODEL_PATH = ENGLISH_MODEL_DIR / "en_US-joe-medium.onnx"



ENGLISH_MODEL_CONFIG = ENGLISH_MODEL_DIR / "en_US-joe-medium.onnx.json"



PIPER_EXE = BASE_DIR.parent / ".venv" / "Scripts" / "piper.exe"







# Nepali TTS: Kala v0.2, installed in VA Assist's active virtual environment.

# Kala downloads its ONNX model on first use and caches it locally.

KALA_SPEAKER = "kala"





READING_ACTIVE = threading.Event()



STOP_READING = threading.Event()











# ============================================================



# TEXT HELPERS



# ============================================================







def normalize_command(text):



          text = (text or "").lower().strip()



          text = re.sub(r"[,.!?;:]+", " ", text)



          return " ".join(text.split())











def configure_english_male_voice(engine):



          """Prefer an installed male Windows TTS voice for English reading."""



          try:



                    voices = engine.getProperty("voices") or []



                    male_name_hints = ("david", "mark", "george", "guy", "ryan", "male", "james", "richard")



                    for voice in voices:



                              name = str(getattr(voice, "name", "") or "").lower()



                              voice_id = str(getattr(voice, "id", "") or "").lower()



                              if any(hint in name or hint in voice_id for hint in male_name_hints):



                                        engine.setProperty("voice", voice.id)






                                        return



          except Exception as error:



                    print("Could not select a specific male English voice; using the default voice:", repr(error))











def contains_nepali(text):



          return any("\u0900" <= char <= "\u097F" for char in (text or ""))











# ============================================================



def contains_nepali(text):
    """Check if the text contains Devanagari script."""
    return any("\u0900" <= char <= "\u097F" for char in str(text or ""))


def contains_english(text):
    """Check if the text contains Latin letters."""
    return any(char.isascii() and char.isalpha() for char in str(text or ""))


def is_nepali_dominant(text):
    """Choose the voice from the writing system in one sentence/headline."""
    text = str(text or "")
    nepali_count = sum(1 for char in text if "\u0900" <= char <= "\u097F")
    english_count = sum(1 for char in text if char.isascii() and char.isalpha())
    if nepali_count > 0 and english_count == 0:
        return True
    return nepali_count > 0 and nepali_count >= (english_count * 0.4)





# SEPARATE ENGLISH TTS (PRETRAINED PIPER MODEL)



# ============================================================







def _find_piper_executable():



          """Find Piper installed in this venv, without using the Nepali model."""



          if PIPER_EXE.is_file():



                    return str(PIPER_EXE)



          found = shutil.which("piper")



          if found:



                    return found



          raise FileNotFoundError(



                    "Piper is not installed in VA Assist's virtual environment. Run: "



                    "python -m pip install piper-tts"



          )











def _play_wav_interruptibly(wav_path, stop_event=None):

          """Play WAV audio; use MCI for reading so another thread can stop it."""

          wav_path = str(wav_path)

          try:
              from .audio_interruption import INTERRUPTION_MANAGER
              if stop_event is None:
                  stop_event = INTERRUPTION_MANAGER.stop_event
          except Exception:
              pass

          if stop_event is not None and stop_event.is_set():

                    return False



          if stop_event is None:

                    import winsound

                    winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_SYNC)

                    return True



          winmm = ctypes.WinDLL("winmm")



          def mci(command):

                    buffer = ctypes.create_unicode_buffer(512)

                    result = winmm.mciSendStringW(command, buffer, len(buffer), 0)

                    if result:

                              error_buffer = ctypes.create_unicode_buffer(512)

                              winmm.mciGetErrorStringW(result, error_buffer, len(error_buffer))

                              raise RuntimeError(error_buffer.value)

                    return buffer.value



          stop_windows_audio()

          try:

                    mci(f'open "{wav_path}" type waveaudio alias va_assist_audio')

                    mci("play va_assist_audio")



                    started = False

                    start_deadline = time.monotonic() + 10.0



                    while not stop_event.is_set():

                              try:

                                        mode = mci("status va_assist_audio mode").lower()

                              except Exception:

                                        if stop_event.is_set():

                                                  return False

                                        raise



                              if mode == "playing":

                                        started = True

                              elif started:

                                        return True

                              elif time.monotonic() >= start_deadline:

                                        raise RuntimeError("Windows audio playback did not start.")



                              time.sleep(0.04)



                    return False



          finally:

                    stop_windows_audio()





def _run_english_piper_tts(text, stop_event=None):



          """Synthesize English with its own pretrained Piper ONNX model."""



          text = str(text or "").strip()



          if not text:



                    return True







          if not ENGLISH_MODEL_PATH.is_file():



                    raise FileNotFoundError(



                              "English Piper model not found: " + str(ENGLISH_MODEL_PATH)



                              + ". Download en_US-joe-medium.onnx and its .onnx.json file first."



                    )



          if not ENGLISH_MODEL_CONFIG.is_file():



                    raise FileNotFoundError(



                              "English Piper config not found: " + str(ENGLISH_MODEL_CONFIG)



                    )







          piper = _find_piper_executable()



          with tempfile.TemporaryDirectory(prefix="vaassist_english_tts_") as temp_dir:



                    wav_path = Path(temp_dir) / "english_speech.wav"



                    command = [



                              piper,



                              "--model", str(ENGLISH_MODEL_PATH),



                              "--config", str(ENGLISH_MODEL_CONFIG),



                              "--output_file", str(wav_path),



                    ]



                    result = subprocess.run(



                              command,



                              # Piper's CLI reads text from stdin; include a newline so the



                              # complete utterance is flushed as one input line on Windows.



                              input=text.rstrip() + "\n",



                              text=True,



                              encoding="utf-8",



                              errors="strict",



                              capture_output=True,



                              cwd=str(BASE_DIR),



                              timeout=180,



                    )



                    if result.returncode != 0:



                              raise RuntimeError(



                                        "English Piper synthesis failed: "



                                        + (result.stderr or result.stdout or f"exit code {result.returncode}")



                              )



                    if not wav_path.is_file() or wav_path.stat().st_size == 0:



                              raise RuntimeError("Piper did not create the English speech WAV file.")







                    import soundfile as sf

                    audio, sample_rate = sf.read(str(wav_path), dtype="float32", always_2d=False)



                    if getattr(audio, "size", 0) == 0:



                              raise RuntimeError("Piper created an empty English speech WAV file.")







                    if stop_event is not None and stop_event.is_set():



                              return False







                    if stop_event is not None and stop_event.is_set():

                              return False



                    return _play_wav_interruptibly(wav_path, stop_event)



          return True











# ============================================================



# SHORT SPEECH



# ============================================================







def _run_kala_tts(text, stop_event=None):
          """Synthesize Nepali with the cached Kala runtime and play its WAV."""
          global _KALA_TTS_MODULE, _KALA_SPEAKERS

          text = str(text or "").strip()
          if not text:
                    return True
          if stop_event is not None and stop_event.is_set():
                    return False

          # Import Kala and enumerate its available speakers only once. The lock
          # also prevents two simultaneous first-use requests from loading it twice.
          if _KALA_TTS_MODULE is None or _KALA_SPEAKERS is None:
                    with _KALA_TTS_LOCK:
                              if _KALA_TTS_MODULE is None or _KALA_SPEAKERS is None:
                                        try:
                                                  import kala_tts
                                        except ImportError as error:
                                                  raise RuntimeError(
                                                            "Kala TTS is not installed in VA Assist's active environment. "
                                                            "Run: python -m pip install kala-tts"
                                                  ) from error
                                        speakers = tuple(kala_tts.list_speakers())
                                        if KALA_SPEAKER not in speakers:
                                                  raise RuntimeError(
                                                            f"Kala speaker '{KALA_SPEAKER}' is unavailable. "
                                                            f"Available speakers: {speakers}"
                                                  )
                                        _KALA_TTS_MODULE = kala_tts
                                        _KALA_SPEAKERS = speakers

          kala_tts = _KALA_TTS_MODULE
          if stop_event is not None and stop_event.is_set():
                    return False

          with tempfile.TemporaryDirectory(prefix="vaassist_kala_tts_") as temp_dir:
                    wav_path = Path(temp_dir) / "nepali_speech.wav"
                    kala_tts.synthesize_to_file(text, str(wav_path), speaker=KALA_SPEAKER)
                    if not wav_path.is_file() or wav_path.stat().st_size == 0:
                              raise RuntimeError("Kala did not create the Nepali speech WAV file.")
                    if stop_event is not None and stop_event.is_set():
                              return False
                    return _play_wav_interruptibly(wav_path, stop_event)


def _speak_with_windows_sapi(message):
    """Speak English through a fresh Windows SAPI engine for each response."""
    global _SYSTEM_TTS_ENGINE

    message = str(message or "").strip()
    if not message:
        return False

    with _SYSTEM_TTS_LOCK:
        engine = None

        try:
            import pyttsx3

            # Create a fresh engine for each speech request.
            # This avoids stale SAPI playback state between responses.
            engine = pyttsx3.init(driverName="sapi5")
            _SYSTEM_TTS_ENGINE = engine

            configure_english_male_voice(engine)
            engine.setProperty("rate", ENGLISH_SPEECH_RATE)
            engine.setProperty("volume", 1.0)

            chunks = split_text_into_chunks(message, max_length=420)

            for chunk in chunks:
                if chunk.strip():
                    engine.say(chunk)

            engine.runAndWait()

            return True

        except Exception as error:
            print("Windows SAPI engine error:", repr(error))
            raise

        finally:
            if engine is not None:
                try:
                    engine.stop()
                except Exception:
                    pass

            _SYSTEM_TTS_ENGINE = None


def _speak_english_segment(segment):
    """Speak an English segment via Windows SAPI (short) or Piper (long)."""
    segment = str(segment or "").strip()
    if not segment:
        return True
    if len(segment) <= 140:
        try:
            return _speak_with_windows_sapi(segment)
        except Exception as error:
            print("Windows SAPI speech error:", repr(error))
    try:
        completed = _run_english_piper_tts(segment)
        if completed:
            return True
        raise RuntimeError("Piper did not complete speech playback.")
    except Exception as piper_error:
        print("English Piper TTS error; trying Windows SAPI fallback:", repr(piper_error))
        try:
            return _speak_with_windows_sapi(segment)
        except Exception as fallback_error:
            print("English speech fallback failed:", repr(fallback_error))
            return False


def split_bilingual_segments(text):
    """Split mixed English and Nepali text into sentence/line segments for TTS."""
    text = str(text or "").strip()
    if not text:
        return []
    has_nep = contains_nepali(text)
    has_eng = contains_english(text)
    if not (has_nep and has_eng):
        return [text]

    raw_segments = re.split(r"(?<=[.!?।\n])\s+", text)
    segments = []
    for seg in raw_segments:
        s = seg.strip()
        if s:
            segments.append(s)
    return segments or [text]


def speak(message):
    """Print and speak every assistant response using the correct language."""
    message = str(message or "").strip()
    if not message:
        return False

    print(f"\nVA Assist: {message}")

    interruption_mgr = None
    try:
        from .audio_interruption import INTERRUPTION_MANAGER
        interruption_mgr = INTERRUPTION_MANAGER
        if interruption_mgr.stop_event.is_set():
            return False
        interruption_mgr.set_speaking(True)
    except Exception:
        pass

    try:
        # If the message contains mixed Nepali and English, segment and speak each appropriately
        segments = split_bilingual_segments(message)
        if len(segments) > 1:
            overall_ok = True
            for seg in segments:
                if interruption_mgr and interruption_mgr.stop_event.is_set():
                    return False
                if contains_nepali(seg):
                    try:
                        ok = bool(_run_kala_tts(seg, stop_event=interruption_mgr.stop_event if interruption_mgr else None))
                        if not ok:
                            overall_ok = False
                    except Exception as error:
                        print("Nepali TTS segment error:", repr(error))
                        overall_ok = False
                else:
                    ok = _speak_english_segment(seg)
                    if not ok:
                        overall_ok = False
            return overall_ok

        if is_nepali_dominant(message):
            try:
                return bool(_run_kala_tts(message, stop_event=interruption_mgr.stop_event if interruption_mgr else None))
            except Exception as error:
                print("Nepali TTS error:", repr(error))
                return False

        return _speak_english_segment(message)
    finally:
        if interruption_mgr:
            interruption_mgr.set_speaking(False)



# ============================================================



# STRICT STOP-READING DETECTION



# ============================================================







STOP_PHRASES = {



          "stop read",



          "stop reading",



          "stop reading now",



          "stop reading please",



          "please stop reading",



          "stop the reading",



          "stop the reading please",



          "stop reading this",



          "stop reading the page",



          "stop reading the article",



          "stop reading the news",



          "stop",



          "stop now",



          "please stop",



          "stop it",



          "रोक",



          "रोक्नु",



          "पढ्न रोक",



          "पढ्न रोक्नु",



          "पढ्न बन्द",



          "पढाइ रोक",



          "stop the article",



          "stop the news",



          "stop speaking",



          "stop talking",



          "cancel reading",



          "cancel the reading",



          "please stop speaking",



          "stop speaking please",



          "पढ्न बन्द गर",



          "पढ्न बन्द गर्नुहोस्",



          "पढाइ बन्द गर",



          "पढाइ बन्द गर्नुहोस्",



          "पढ्न रोक्नुहोस्",



}











def is_stop_command(text):



          """Only accept complete, explicit stop-reading and interruption phrases."""

          try:
                    from .audio_interruption import is_interruption_command
                    if is_interruption_command(text):
                              return True
          except Exception:
                    pass

          text = normalize_command(text)



          text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)



          text = " ".join(text.split())







          if text in STOP_PHRASES:



                    return True







          # Recognize natural variations in English and Nepali without requiring



          # the speech recognizer to return the exact same full phrase every time.



          if ("stop" in text and any(word in text for word in ("read", "reading", "speak", "talk"))):



                    return True



          if any(word in text for word in ("रोक", "बन्द")) and any(word in text for word in ("पढ", "पढाइ", "सुन्न", "बोल")):



                    return True







          # Allow polite prefixes but never match partial words.



          text = re.sub(



                    r"^(?:please|hey maya|maya|va assist)\s+",



                    "",



                    text,



          )



          return text in STOP_PHRASES











def stop_windows_audio():

          """Stop active WAV playback without terminating the VA Assist process."""

          try:

                    import winsound

                    winsound.PlaySound(None, winsound.SND_PURGE)

          except Exception:

                    pass



          try:

                    winmm = ctypes.WinDLL("winmm")

                    winmm.mciSendStringW("stop va_assist_audio", None, 0, 0)

                    winmm.mciSendStringW("close va_assist_audio", None, 0, 0)

          except Exception:

                    pass


def pause_windows_audio():
          """Pause active WAV playback."""
          try:
                    winmm = ctypes.WinDLL("winmm")
                    winmm.mciSendStringW("pause va_assist_audio", None, 0, 0)
                    return True
          except Exception:
                    return False


def resume_windows_audio():
          """Resume active WAV playback."""
          try:
                    winmm = ctypes.WinDLL("winmm")
                    winmm.mciSendStringW("resume va_assist_audio", None, 0, 0)
                    return True
          except Exception:
                    return False













def stop_command_watcher(done_event, stop_event):



          """Listen continuously for explicit stop-reading commands during TTS."""



          _ensure_audio_dependencies()

          recognizer = sr.Recognizer()



          recognizer.dynamic_energy_threshold = True



          recognizer.pause_threshold = 0.35







          while not done_event.is_set() and not stop_event.is_set():



                    try:



                              # A slightly longer sample improves recognition of the full phrase,



                              # while still allowing the watcher to interrupt playback promptly.



                              recording = sd.rec(



                                        int(1.6 * SAMPLE_RATE),



                                        samplerate=SAMPLE_RATE,



                                        channels=1,



                                        dtype="int16",



                                        device=_resolve_microphone_device(),



                                        blocking=True,



                              )







                              if done_event.is_set():



                                        break







                              audio = sr.AudioData(



                                        recording.reshape(-1).tobytes(),



                                        SAMPLE_RATE,



                                        2,



                              )







                              for language in ("en-US", "ne-NP"):



                                        try:



                                                  phrase = recognizer.recognize_google(



                                                            audio,



                                                            language=language,



                                                  ).strip()







                                                  if not phrase:



                                                            continue







                                                  if is_stop_command(phrase):



                                                            stop_event.set()



                                                            STOP_READING.set()



                                                            stop_windows_audio()



                                                            try:



                                                                      import winsound



                                                                      winsound.PlaySound(None, winsound.SND_PURGE)



                                                            except Exception:



                                                                      pass



                                                            return







                                                  # It may have been decoded under the wrong language;



                                                  # also try Nepali/English before deciding it is not a stop.



                                                  continue







                                        except sr.UnknownValueError:



                                                  # Try the other language if this language did not decode it.



                                                  continue







                                        except sr.RequestError as error:



                                                  print("Stop recognition service error:", error)



                                                  break







                    except Exception as error:



                              if not done_event.is_set():



                                        print("Stop listener error:", repr(error))



                              time.sleep(0.15)











# ============================================================



# LONG-TEXT READING



# ============================================================







def split_text_into_chunks(text, max_length=350):

          """Keep each supplied line as one complete speech unit.



          The headline reader supplies one headline per line. Keeping the line intact

          prevents abbreviations and punctuation inside a headline from splitting it

          into separate utterances. Long page-text lines are split only at whitespace.

          """

          text = str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()

          if not text:

                    return []



          chunks = []

          for raw_line in text.split("\n"):

                    line = re.sub(r"[**\t** ]+", " ", raw_line).strip()

                    if not line:

                              continue

                    while len(line) > max_length:

                              cut = line.rfind(" ", 0, max_length + 1)

                              if cut <= 0:

                                        cut = max_length

                              chunks.append(line[:cut].strip())

                              line = line[cut:].strip()

                    if line:

                              chunks.append(line)

          return chunks









def speak_long_text(text):

          """Read page text/headlines, selecting Kala or English Piper per chunk."""

          text = str(text or "").strip()

          if not text:

                    return False



          STOP_READING.clear()

          stop_event = threading.Event()

          done_event = threading.Event()

          READING_ACTIVE.set()



          watcher = threading.Thread(

                    target=stop_command_watcher,

                    args=(done_event, stop_event),

                    daemon=True,

          )

          watcher.start()



          interrupted = False

          failed_chunks = []

          try:

                    chunks = split_text_into_chunks(text)

                    total_chunks = len(chunks)

                    for index, chunk in enumerate(chunks, start=1):

                              if stop_event.is_set() or STOP_READING.is_set():

                                        break



                              nepali_chars = sum(1 for char in chunk if "\u0900" <= char <= "\u097F")

                              english_chars = sum(1 for char in chunk if char.isascii() and char.isalpha())

                              use_kala = is_nepali_dominant(chunk)

                              engine_name = "KALA (Nepali)" if use_kala else "PIPER (English)"

                              print(f"[READ ALOUD {index}/{total_chunks}] {engine_name}: {chunk}")

                              print(f"[LANGUAGE CHECK] Devanagari={nepali_chars}, Latin={english_chars}")



                              try:

                                        if use_kala:

                                                  completed = _run_kala_tts(chunk, stop_event=stop_event)

                                        else:

                                                  completed = _run_english_piper_tts(chunk, stop_event=stop_event)

                              except Exception as chunk_error:

                                        # A failed headline must not prevent the remaining titles from

                                        # being attempted in their original page order.

                                        failed_chunks.append((index, chunk, repr(chunk_error)))

                                        print(f"[READ ALOUD ERROR {index}/{total_chunks}] {repr(chunk_error)}")

                                        continue



                              if not completed:

                                        if stop_event.is_set() or STOP_READING.is_set():

                                                  break

                                        failed_chunks.append((index, chunk, "Audio playback did not complete."))

                                        print(f"[READ ALOUD ERROR {index}/{total_chunks}] Audio playback did not complete.")



                    interrupted = stop_event.is_set() or STOP_READING.is_set()

                    if failed_chunks and not interrupted:

                              print(f"[READ ALOUD SUMMARY] {len(failed_chunks)} of {total_chunks} speech units could not be played.")



          except Exception as error:

                    print("Reading error:", repr(error))

                    if not stop_event.is_set():

                              speak("I could not read this page aloud.")



          finally:

                    done_event.set()

                    READING_ACTIVE.clear()

                    if stop_event.is_set() or STOP_READING.is_set():

                              stop_windows_audio()

                    watcher.join(timeout=1.5)



          return interrupted





# ============================================================



# WAKE WORD



# ============================================================







def listen_for_wake_word(should_stop_fn=None):

          """Listen for the wake word using one cached ONNX model instance.



          The previous implementation rebuilt the ONNX model every time the

          assistant returned to wake-word listening. Model initialisation is

          expensive, so keep the model alive for the lifetime of this process.

          """

          global _WAKEWORD_MODEL

          _ensure_audio_dependencies()

          if _WAKEWORD_MODEL is None:

                    _preload_wakeword_model()



          model = _WAKEWORD_MODEL

          print("\nWaiting for 'Hey Maya'...")



          with sd.RawInputStream(



                    samplerate=SAMPLE_RATE,



                    blocksize=WAKE_FRAME_SIZE,



                    channels=1,



                    dtype="int16",



                    device=_resolve_microphone_device(),



          ) as stream:







                    while True:
                              if should_stop_fn and should_stop_fn():
                                        return False

                              audio_bytes, _ = stream.read(WAKE_FRAME_SIZE)



                              audio_frame = np.frombuffer(audio_bytes, dtype=np.int16)



                              prediction = model.predict(audio_frame)



                              score = float(prediction.get("hey_maya", 0.0))







                              if score >= WAKE_WORD_THRESHOLD:



                                        print(f"Wake word detected: {score:.2f}")



                                        return True











# ============================================================



# SPEECH RECOGNITION



# ============================================================







def listen_for_command(should_stop_fn=None, start_timeout_seconds=None):



          # Give the user a clear 3-second gap after VA Assist finishes speaking.
          # This prevents the microphone from reopening immediately and helps
          # avoid capturing the tail of the assistant's own audio.
          print(f"\nWaiting {POST_RESPONSE_LISTEN_DELAY:.0f} seconds before listening...")
          time.sleep(POST_RESPONSE_LISTEN_DELAY)
          print("Listening... Speak your command when ready.")







          recognizer = sr.Recognizer()



          audio_frames = []



          frame_seconds = COMMAND_FRAME_SIZE / SAMPLE_RATE







          silence_frames_needed = max(
                    1,
                    int(SILENCE_DURATION / frame_seconds),
          )
          max_frames = int(MAX_COMMAND_DURATION / frame_seconds)
          effective_start_timeout = float(start_timeout_seconds) if start_timeout_seconds is not None else SPEECH_START_TIMEOUT
          start_timeout_frames = max(1, int(effective_start_timeout / frame_seconds))
          pre_speech_frames_count = max(1, int(PRE_SPEECH_BUFFER_DURATION / frame_seconds))
          post_speech_padding_frames = max(1, int(POST_SPEECH_PADDING_DURATION / frame_seconds))
          pre_speech_buffer = deque(maxlen=pre_speech_frames_count)







          try:



                    with sd.RawInputStream(



                              samplerate=SAMPLE_RATE,



                              blocksize=COMMAND_FRAME_SIZE,



                              channels=1,



                              dtype="int16",



                              device=_resolve_microphone_device(),



                    ) as stream:







                              noise_levels = []







                              for _ in range(max(1, int(0.5 / frame_seconds))):



                                        data, _ = stream.read(COMMAND_FRAME_SIZE)



                                        samples = np.frombuffer(data, dtype=np.int16)



                                        rms = np.sqrt(



                                                  np.mean(samples.astype(np.float32) ** 2)



                                        )



                                        noise_levels.append(rms)







                              noise_level = float(np.median(noise_levels))



                              threshold = max(250.0, noise_level * 2.5)







                              print("Ready. Speak now.")
                              try:
                                  from .terminal_logger import TERMINAL_LOGGER
                                  TERMINAL_LOGGER.voice("Speak now...")
                              except Exception:
                                  pass







                              speech_started = False



                              silent_frames = 0



                              frames_after_start = 0







                              for _ in range(max_frames + start_timeout_frames):
                                        if should_stop_fn and should_stop_fn():
                                                  return None

                                        data, _ = stream.read(COMMAND_FRAME_SIZE)



                                        samples = np.frombuffer(data, dtype=np.int16)
                                        rms = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))

                                        if not speech_started:
                                                  pre_speech_buffer.append(data)
                                                  # Adaptive noise floor tracking via EMA
                                                  noise_level = 0.95 * noise_level + 0.05 * rms
                                                  threshold = max(250.0, noise_level * 2.5)

                                                  if rms >= threshold:
                                                            speech_started = True
                                                            # Prepend pre-speech buffer so early words/phonemes are preserved
                                                            audio_frames.extend(pre_speech_buffer)
                                                            frames_after_start = len(audio_frames)
                                                            print("Speech detected...")
                                                  continue

                                        audio_frames.append(data)
                                        frames_after_start += 1

                                        if rms < threshold:
                                                  silent_frames += 1
                                        else:
                                                  silent_frames = 0

                                        if silent_frames >= silence_frames_needed:
                                                  # Capture post-speech padding frames to preserve trailing audio
                                                  for _ in range(post_speech_padding_frames):
                                                            try:
                                                                pad_data, _ = stream.read(COMMAND_FRAME_SIZE)
                                                                audio_frames.append(pad_data)
                                                            except Exception:
                                                                break
                                                  break

                                        if frames_after_start >= max_frames:
                                                  break







                              if not speech_started:



                                        print("No speech detected. Try again.")

                                        print("[VOICE DIAGNOSTIC] NO_SPEECH_DETECTED")



                                        return None







                    audio = sr.AudioData(



                              b"".join(audio_frames),



                              SAMPLE_RATE,



                              2,



                    )







                    print("Recognizing speech...")







                    for language in ("en-US", "ne-NP"):



                              try:



                                        command = recognizer.recognize_google(



                                                  audio,



                                                  language=language,



                                        ).strip()







                                        if command:



                                                  print("You said:", command)

                                                  print(f"[VOICE DIAGNOSTIC] TRANSCRIPTION_SUCCESS: {command}")



                                                  return command







                              except sr.UnknownValueError:



                                        continue







                              except sr.RequestError as error:



                                        print("Speech recognition error:", error)

                                        print(f"[VOICE DIAGNOSTIC] TRANSCRIPTION_FAILED: {error}")



                                        speak(



                                                  "Speech recognition is unavailable. "



                                                  "Please check your internet connection."



                                        )



                                        return None







                    print("[VOICE DIAGNOSTIC] TRANSCRIPTION_FAILED: could not understand audio")

                    speak("Sorry, I could not understand. Please try again.")







          except Exception as error:



                    print("Microphone error:", repr(error))



                    speak("There was a problem listening.")







          return None











# ============================================================



# WORD COMMANDS



# ============================================================







def is_open_word_command(command):



          return normalize_command(command) in {



                    "open word",



                    "open microsoft word",



                    "create word document",



                    "create a word document",



                    "new word document",



                    "open a word document",



                    "open a new word document",



          }











def is_start_writing_command(command):



          return normalize_command(command) in {



                    "start writing",



                    "start dictation",



                    "begin writing",



                    "begin dictation",



                    "start typing",



          }











def is_stop_writing_command(command):



          return normalize_command(command) in {



                    "stop writing",



                    "stop dictation",



                    "finish writing",



                    "finish dictation",



                    "end dictation",



          }











def is_save_command(command):



          return normalize_command(command) in {



                    "save",



                    "save document",



                    "save my document",



                    "save the document",



                    "save file",



                    "save this document",



          }











def is_sleep_command(command):



          return normalize_command(command) in {



                    "stop listening",



                    "go to sleep",



                    "sleep now",



          }











def is_exit_command(command):
          return normalize_command(command) in {
                    "stop va assist",
                    "exit va assist",
                    "quit va assist",
                    "close va assist",
                    "shut down va assist",
                    "shutdown va assist",
                    "exit the application",
                    "close va assist completely",
                    "stop the va assist application",
                    "shut down the application",
                    "shutdown the application",
                    "close the application",
          }











# ============================================================



# WORD SAVE HELPERS



# ============================================================







def choose_folder_with_dialog():



          try:



                    import tkinter as tk



                    from tkinter import filedialog







                    root = tk.Tk()



                    root.withdraw()



                    root.attributes("-topmost", True)







                    folder = filedialog.askdirectory(



                              title="Choose where to save your Word document"



                    )



                    root.destroy()







                    return Path(folder) if folder else None







          except Exception as error:



                    print("Folder picker error:", repr(error))



                    speak("I could not open the folder picker.")



                    return None











def resolve_save_folder(location):



          location = normalize_command(location)







          folders = {



                    "desktop": "Desktop",



                    "my desktop": "Desktop",



                    "documents": "Documents",



                    "my documents": "Documents",



                    "document folder": "Documents",



                    "downloads": "Downloads",



                    "my downloads": "Downloads",



          }







          if location in {



                    "choose folder",



                    "choose a folder",



                    "browse",



                    "other folder",



                    "select folder",



          }:



                    return choose_folder_with_dialog()







          folder_name = folders.get(location)



          return Path.home() / folder_name if folder_name else None











def parse_save_command(command):



          text = normalize_command(command)







          pattern = (



                    r"^(?:save(?:\s+my|\s+the)?\s+(?:word\s+)?document|"



                    r"save\s+file|save)"



                    r"\s+(?:to|in|on)\s+"



                    r"(desktop|my desktop|documents|my documents|downloads|my downloads)"



                    r"(?:\s+(?:with\s+)?(?:the\s+)?(?:file\s+)?"



                    r"name(?:\s+is)?\s+(.+))?$"



          )







          match = re.match(pattern, text)



          if not match:



                    return None, None







          folder = resolve_save_folder(match.group(1))



          filename = match.group(2).strip(" .") if match.group(2) else None



          return folder, filename











def get_save_details(command):



          folder, filename = parse_save_command(command)







          if folder is None:



                    while True:



                              speak(



                                        "Where should I save the document? "



                                        "Say Desktop, Documents, Downloads, or Choose folder."



                              )



                              location = listen_for_command()







                              if not location:



                                        continue







                              folder = resolve_save_folder(location)



                              if folder:



                                        break







                              speak(



                                        "Please say Desktop, Documents, Downloads, or Choose folder."



                              )







          if not filename:



                    speak("What file name would you like?")



                    filename = listen_for_command()







                    while not filename or not filename.strip():



                              speak("I did not catch the file name. Please say it again.")



                              filename = listen_for_command()







          filename = re.sub(



                    r"^(?:(?:the\s+)?(?:file\s+)?name(?:\s+is)?\s+)",



                    "",



                    filename.strip(),



                    flags=re.IGNORECASE,



          ).strip(" .")







          return folder, filename











# ============================================================



# MAIN ASSISTANT LOOP



# ============================================================







def _run_browser_command_with_ack(command):
          """Start browser work immediately, acknowledge, then return its result.

          The browser handler remains unchanged and runs in its own daemon thread.
          The main voice loop waits for completion after the acknowledgement, so
          the existing read-aloud stop watcher keeps exclusive microphone access.
          """
          result = {"handled": False, "response": "", "error": None}
          finished = threading.Event()

          def _browser_worker():
                    try:
                              browser_handler = _load_browser_handler()
                              result["handled"], result["response"] = browser_handler(command)
                    except Exception as error:
                              result["error"] = error
                    finally:
                              finished.set()

          worker = threading.Thread(
                    target=_browser_worker,
                    name="VA-Assist-Browser-Command",
                    daemon=True,
          )
          worker.start()

          if is_nepali_dominant(command):
                    speak("हुन्छ, म यो काम गर्दैछु।")
          else:
                    speak("Okay, I'm working on that.")

          # Preserve sequential browser/read-aloud behaviour. In particular,
          # do not start another microphone listener while page narration's
          # stop-command watcher is active.
          finished.wait()
          worker.join(timeout=0.1)
          return result["handled"], result["response"], result["error"]


def main():



          if not MODEL_PATH.is_file():



                    print("Wake-word model not found:", MODEL_PATH)



                    print("Expected model location:", MODEL_PATH)



                    return







          word = None



          dictation_mode = False



          # Start importing audio dependencies and loading the ONNX wake model in the

          # background while the short startup prompt is played.

          preload_thread = threading.Thread(

                    target=_preload_wakeword_model,

                    name="VA-Assist-Wakeword-Preload",

                    daemon=True,

          )

          preload_thread.start()

          dispatcher = _load_dispatcher()
          dispatcher.set_tts_speaker(speak)

          speak("Hello! How can I help you?")







          try:



                    while True:
                              try:
                                        dispatcher.broadcast_event("status", {"status": "idle", "wake_word": "waiting"})
                              except Exception:
                                        pass

                              listen_for_wake_word()



                              try:

                                        dispatcher.broadcast_event("wake_word", {"detected": True, "status": "listening"})

                              except Exception:

                                        pass



                              speak("Yes? I am listening.")







                              while True:



                                        command = listen_for_command()







                                        # Recognition failures should not close VA Assist.



                                        if not command:
                                                  if dictation_mode:
                                                            continue
                                                  else:
                                                            break







                                        normalized = normalize_command(command)







                                        print(



                                                  "Current mode:",



                                                  "Dictation" if dictation_mode else "Command",



                                        )







                                        # Stop only active narration, not the whole assistant.



                                        if is_stop_command(command):



                                                  if READING_ACTIVE.is_set():



                                                            STOP_READING.set()



                                                  else:



                                                            speak(



                                                                      "I am not reading anything right now. "



                                                                      "What can I do next for you?"



                                                            )



                                                  continue







                                        if is_exit_command(command):



                                                  dictation_mode = False



                                                  speak("Stopping VA Assist. Goodbye.")



                                                  return







                                        if is_sleep_command(command):



                                                  dictation_mode = False



                                                  speak("Okay. Say Hey Maya when you need me.")



                                                  break



                                        # Universal intent engine and multi-module dispatcher

                                        try:

                                                  handled, disp_response = dispatcher.execute_command(command)

                                                  if handled:
                                                            if not dictation_mode:
                                                                      break
                                                            time.sleep(3.0)
                                                            continue

                                        except Exception as disp_err:

                                                  print("Dispatcher error:", repr(disp_err))
                                                  print(f"[VOICE DIAGNOSTIC] COMMAND_EXECUTION_FAILED: {command} - {repr(disp_err)}")







                                        # Open Word.



                                        if is_open_word_command(command):



                                                  try:



                                                            if word is None:

                                                                      word = _load_word_controller()

                                                            word.open_new_document()



                                                            dictation_mode = False



                                                            speak(



                                                                      "A new Word document is open. "



                                                                      "Say start writing when you are ready."



                                                            )



                                                  except Exception as error:



                                                            print("Word error:", repr(error))



                                                            speak("I could not open Word.")



                                                  continue







                                        # Save Word document.



                                        folder, _ = parse_save_command(command)







                                        if is_save_command(command) or folder is not None:



                                                  try:



                                                            if word is None:

                                                                      word = _load_word_controller()

                                                            save_folder, filename = get_save_details(command)







                                                            if save_folder is None:



                                                                      speak("Saving was cancelled.")



                                                                      continue







                                                            saved_path = word.save_document(



                                                                      save_folder=save_folder,



                                                                      filename=filename,



                                                            )







                                                            print("Saved document:", saved_path)



                                                            speak(



                                                                      f"Your document has been saved as "



                                                                      f"{Path(saved_path).name}."



                                                            )







                                                  except Exception as error:



                                                            print("Word save error:", repr(error))



                                                            speak(



                                                                      "I could not save the document. Please try again."



                                                            )



                                                  continue







                                        # Start Word dictation.



                                        if is_start_writing_command(command):



                                                  try:



                                                            if word is None:

                                                                      word = _load_word_controller()

                                                            word.ensure_document()



                                                            dictation_mode = True



                                                            speak(



                                                                      "Dictation started. Speak naturally. "



                                                                      "Say stop writing when you are finished."



                                                            )



                                                  except Exception as error:



                                                            print("Word error:", repr(error))



                                                            speak("I could not prepare the Word document.")



                                                  continue







                                        # Stop Word dictation.



                                        if is_stop_writing_command(command):



                                                  if dictation_mode:



                                                            dictation_mode = False



                                                            speak(



                                                                      "Dictation stopped. "



                                                                      "Say save document to save your work."



                                                            )



                                                  else:



                                                            speak("Dictation is not currently active.")



                                                  continue







                                        # While dictating, send speech to Word.



                                        if dictation_mode:



                                                  try:



                                                            word.type_text(command)



                                                            print("Dictated text:", command)



                                                  except Exception as error:



                                                            print("Word typing error:", repr(error))



                                                            speak("I could not type that text into Word.")



                                                  continue







                                        # Browser, search, and read-aloud commands.
                                        # The browser handler itself is deliberately not modified.
                                        try:
                                                  handled, response, browser_error = _run_browser_command_with_ack(command)

                                                  if browser_error is not None:
                                                            raise browser_error

                                                  if handled:
                                                            if response:
                                                                      if response.startswith("READ_ALOUD_NE:"):
                                                                                article = response[len("READ_ALOUD_NE:"):].strip()
                                                                                if speak_long_text(article):
                                                                                          speak("Reading stopped. What can I do next for you?")
                                                                      elif response.startswith("READ_ALOUD:"):
                                                                                article = response[len("READ_ALOUD:"):].strip()
                                                                                if speak_long_text(article):
                                                                                          speak("Reading stopped. What can I do next for you?")
                                                                      else:
                                                                                speak(response)
                                                            continue

                                        except Exception as error:
                                                  print("Browser command error:", repr(error))
                                                  speak("I could not complete that browser command. Please try again.")
                                                  continue


                                        # Other general commands.



                                        try:



                                                  general_handler = _load_general_handler()

                                                  handled = general_handler(command)



                                                  if handled:



                                                            continue







                                        except Exception as error:



                                                  print("General command error:", repr(error))







                                        print("Command not handled; continuing to listen.")
                                        print(f"[VOICE DIAGNOSTIC] COMMAND_NOT_UNDERSTOOD: {command}")



                                        speak(



                                                  "I did not understand that command. "



                                                  "Please try another command."



                                        )







                                        time.sleep(0.2)







          except KeyboardInterrupt:



                    print("\nVA Assist stopped by keyboard.")







          except Exception as error:



                    print("VA Assist error:", repr(error))







          finally:



                    stop_windows_audio()



                    print("VA Assist has stopped.")











if __name__ == "__main__":



          main()