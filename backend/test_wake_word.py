
import queue
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
import pyttsx3
from openwakeword.model import Model

SAMPLE_RATE = 16000
FRAME_SIZE = 1280
THRESHOLD = 0.5
MICROPHONE_DEVICE = 1
COOLDOWN_SECONDS = 3

MODEL_PATH = Path(__file__).parent / "models" / "hey_maya.onnx"

audio_queue = queue.Queue()
is_speaking = False


def audio_callback(indata, frames, timing, status):
    if status:
        print("Audio status:", status)

    if not is_speaking:
        audio_queue.put(bytes(indata))


def speak(message):
    global is_speaking

    is_speaking = True
    try:
        print("VA Assist:", message)

        engine = pyttsx3.init()
        engine.setProperty("rate", 170)
        engine.say(message)
        engine.runAndWait()
        engine.stop()
    finally:
        is_speaking = False

    # Remove audio captured around the spoken response.
    while not audio_queue.empty():
        try:
            audio_queue.get_nowait()
        except queue.Empty:
            break


def main():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

    print("Loading custom hey_maya model...")

    model = Model(
        wakeword_models=[str(MODEL_PATH)],
        inference_framework="onnx",
    )

    model_name = "hey_maya"

    print("Loaded models:", list(model.models.keys()))
    print("VA Assist is running.")
    print("Say 'Hey Maya' to activate VA Assist.")
    print("Press Ctrl+C to stop.\n")

    last_detection = 0.0

    with sd.RawInputStream(
        device=MICROPHONE_DEVICE,
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="int16",
        blocksize=FRAME_SIZE,
        callback=audio_callback,
    ):
        while True:
            audio_bytes = audio_queue.get()

            if is_speaking:
                continue

            audio_frame = np.frombuffer(
                audio_bytes,
                dtype=np.int16,
            )

            predictions = model.predict(audio_frame)
            score = float(predictions.get(model_name, 0.0))

            now = time.monotonic()

            if (
                score >= THRESHOLD
                and now - last_detection >= COOLDOWN_SECONDS
            ):
                last_detection = now

                print(f"\nWake word detected! Confidence: {score:.3f}")

                model.reset()

                while not audio_queue.empty():
                    try:
                        audio_queue.get_nowait()
                    except queue.Empty:
                        break

                speak("Hello! How can I help you today?")

                model.reset()
                last_detection = time.monotonic()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nVA Assist stopped.")
    except Exception as error:
        print("\nError:", error)
