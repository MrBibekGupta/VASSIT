"""Deep Audio Pipeline and Simulated Voice Cycle Verification."""

import sys
import time
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

from openwakeword.model import Model
from backend.voice_assistant_test import SAMPLE_RATE, WAKE_FRAME_SIZE, WAKE_WORD_THRESHOLD, _resolve_microphone_device
import speech_recognition as sr

def test_pipeline():
    print("=== Testing Audio Pipeline & Inference Performance ===")

    # 1. Device resolution
    dev_id = _resolve_microphone_device()
    print(f"1. Target microphone device: ID {dev_id}")

    # 2. Model performance across 100 consecutive frames (representing 8 seconds of continuous audio)
    model_path = ROOT / "backend" / "models" / "hey_maya.onnx"
    oww = Model(wakeword_models=[str(model_path)], inference_framework="onnx")

    latencies = []
    scores = []
    # Generate 100 frames of realistic acoustic noise
    for _ in range(100):
        # 1280 int16 samples = 80ms chunk
        synthetic_frame = np.random.normal(0, 200, size=WAKE_FRAME_SIZE).astype(np.int16)
        t0 = time.perf_counter()
        pred = oww.predict(synthetic_frame)
        dt = (time.perf_counter() - t0) * 1000  # ms
        latencies.append(dt)
        scores.append(float(pred.get("hey_maya", 0.0)))

    avg_lat = sum(latencies) / len(latencies)
    max_lat = max(latencies)
    max_score = max(scores)

    print(f"2. Processed 100 audio frames (8.0 seconds total audio).")
    print(f"   Avg inference latency: {avg_lat:.2f} ms per frame (Budget: 80 ms)")
    print(f"   Max inference latency: {max_lat:.2f} ms")
    print(f"   Background noise max false-positive score: {max_score:.4f} (Threshold: {WAKE_WORD_THRESHOLD})")

    assert avg_lat < 15.0, f"Inference is too slow ({avg_lat:.2f} ms > 15 ms)"
    assert max_score < WAKE_WORD_THRESHOLD, f"False positive triggered by background noise: {max_score} >= {WAKE_WORD_THRESHOLD}"
    print("   Performance and false-positive rejection: PASS")

    # 3. Speech recognition object instantiation & conversion
    r = sr.Recognizer()
    # 2 seconds of synthetic 16kHz 16-bit mono silence
    raw_pcm = np.zeros(SAMPLE_RATE * 2, dtype=np.int16).tobytes()
    audio_data = sr.AudioData(raw_pcm, SAMPLE_RATE, 2)
    assert audio_data.sample_rate == 16000
    assert audio_data.sample_width == 2
    print(f"3. SpeechRecognizer AudioData container created: {len(raw_pcm)} bytes at {audio_data.sample_rate}Hz, sample width: {audio_data.sample_width}")
    print("=== AUDIO PIPELINE TESTS PASSED ===")

if __name__ == "__main__":
    test_pipeline()
