"""Comprehensive Hands-Free Voice Assistant and Hey Maya Verification Suite."""

import os
import sys
import time
from pathlib import Path

# Setup paths
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
sys.path.insert(0, str(root / "backend"))

results = {}

def run_test_a():
    print("========================================")
    print("TEST A: Backend & API Subsystem")
    print("========================================")
    
    # 1. Python compilation
    import py_compile
    try:
        py_compile.compile(str(root / "backend" / "main.py"), doraise=True)
        py_compile.compile(str(root / "backend" / "voice_service.py"), doraise=True)
        py_compile.compile(str(root / "backend" / "voice_assistant_test.py"), doraise=True)
        py_compile.compile(str(root / "backend" / "dispatcher.py"), doraise=True)
        print("  [PASS] Python compilation: Clean")
        results["A1_Compilation"] = "PASS"
    except Exception as e:
        print(f"  [FAIL] Python compilation: {e}")
        results["A1_Compilation"] = f"FAIL: {e}"

    # 2. Package imports
    try:
        from backend import main, dispatcher, voice_service, voice_assistant_test
        print("  [PASS] Package imports: Clean")
        results["A2_Imports"] = "PASS"
    except Exception as e:
        print(f"  [FAIL] Package imports: {e}")
        results["A2_Imports"] = f"FAIL: {e}"

    # 3. MongoDB connection
    try:
        from pymongo import MongoClient
        mc = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=2000)
        mc.admin.command("ping")
        db = mc["va_assist"]
        col = db["conversations"]
        count = col.count_documents({})
        print(f"  [PASS] MongoDB connection: Connected to va_assist ({count} conversations)")
        results["A3_MongoDB"] = "PASS"
    except Exception as e:
        print(f"  [FAIL] MongoDB connection: {e}")
        results["A3_MongoDB"] = f"FAIL: {e}"

    # 4. Command execution via dispatcher
    try:
        handled, resp = dispatcher.execute_command("hello")
        assert handled is True
        assert len(resp) > 0
        print(f"  [PASS] Dispatcher command execution: '{resp}'")
        results["A4_Command"] = "PASS"
    except Exception as e:
        print(f"  [FAIL] Dispatcher command: {e}")
        results["A4_Command"] = f"FAIL: {e}"


def run_test_b():
    print("\n========================================")
    print("TEST B: Wake-Word Model ('Hey Maya')")
    print("========================================")

    model_path = root / "backend" / "models" / "hey_maya.onnx"
    # 1. Model file existence
    if model_path.is_file():
        size_kb = model_path.stat().st_size / 1024
        print(f"  [PASS] Model file exists: {model_path.name} ({size_kb:.1f} KB)")
        results["B1_ModelExists"] = "PASS"
    else:
        print(f"  [FAIL] Model file missing: {model_path}")
        results["B1_ModelExists"] = "FAIL"
        return

    # 2. Load model into openwakeword
    import numpy as np
    try:
        from openwakeword.model import Model
        start = time.perf_counter()
        oww = Model(wakeword_models=[str(model_path)], inference_framework="onnx")
        load_time = time.perf_counter() - start
        assert "hey_maya" in oww.models
        print(f"  [PASS] Model loaded into openwakeword in {load_time:.2f}s with key 'hey_maya'")
        results["B2_ModelLoad"] = "PASS"
    except Exception as e:
        print(f"  [FAIL] Model loading failed: {e}")
        results["B2_ModelLoad"] = f"FAIL: {e}"
        return

    # 3. Audio frame inference & prediction scores
    try:
        frame_zeros = np.zeros(1280, dtype=np.int16)
        pred_zeros = oww.predict(frame_zeros)
        score_zeros = float(pred_zeros.get("hey_maya", -1.0))
        assert 0.0 <= score_zeros <= 1.0

        # Synthetic non-zero frame
        frame_noise = np.random.randint(-100, 100, size=1280, dtype=np.int16)
        pred_noise = oww.predict(frame_noise)
        score_noise = float(pred_noise.get("hey_maya", -1.0))

        print(f"  [PASS] Inference pipeline operational. Zeros score: {score_zeros:.4f}, Noise score: {score_noise:.4f}")
        results["B3_Inference"] = "PASS"
    except Exception as e:
        print(f"  [FAIL] Inference failed: {e}")
        results["B3_Inference"] = f"FAIL: {e}"

    # 4. Threshold verification
    try:
        from backend.voice_assistant_test import WAKE_WORD_THRESHOLD
        assert WAKE_WORD_THRESHOLD == 0.5
        print(f"  [PASS] Detection threshold verified: {WAKE_WORD_THRESHOLD}")
        results["B4_Threshold"] = "PASS"
    except Exception as e:
        print(f"  [FAIL] Threshold verification: {e}")
        results["B4_Threshold"] = f"FAIL: {e}"


def run_test_c():
    print("\n========================================")
    print("TEST C: Microphone Hardware & Capture")
    print("========================================")

    import sounddevice as sd
    import numpy as np

    # 1. Device resolution
    try:
        from backend.voice_assistant_test import _resolve_microphone_device
        dev_id = _resolve_microphone_device()
        dev_info = sd.query_devices(dev_id)
        assert dev_info["max_input_channels"] > 0
        print(f"  [PASS] Microphone device resolved: ID {dev_id} - '{dev_info['name']}' ({dev_info['max_input_channels']} channels)")
        results["C1_DeviceResolution"] = "PASS"
    except Exception as e:
        print(f"  [FAIL] Microphone device resolution: {e}")
        results["C1_DeviceResolution"] = f"FAIL: {e}"
        return

    # 2. Live audio capture test (read 10 frames from microphone stream)
    try:
        dev_id = _resolve_microphone_device()
        frames_captured = 0
        rms_values = []
        with sd.RawInputStream(
            samplerate=16000,
            blocksize=1280,
            channels=1,
            dtype="int16",
            device=dev_id,
        ) as stream:
            for _ in range(10):
                data, _ = stream.read(1280)
                samples = np.frombuffer(data, dtype=np.int16)
                rms = np.sqrt(np.mean(samples.astype(np.float32) ** 2))
                rms_values.append(rms)
                frames_captured += 1

        avg_rms = sum(rms_values) / len(rms_values)
        print(f"  [PASS] Live audio stream active: {frames_captured} frames captured (avg RMS: {avg_rms:.1f})")
        results["C2_LiveAudioFrames"] = "PASS"
    except Exception as e:
        print(f"  [FAIL] Live audio capture: {e}")
        results["C2_LiveAudioFrames"] = f"FAIL: {e}"


def run_test_d():
    print("\n========================================")
    print("TEST D: VoiceService Lifecycle & Hands-Free Loop")
    print("========================================")

    try:
        from backend.voice_service import voice_service

        # 1. Initial status check
        st = voice_service.get_status()
        assert "running" in st and "state" in st
        print(f"  [PASS] Initial voice service state: {st['state']}")
        results["D1_StatusCheck"] = "PASS"

        # 2. Pause and Resume control
        voice_service.pause()
        st_paused = voice_service.get_status()
        assert st_paused["paused"] is True
        print("  [PASS] Pause control: VoiceService paused")

        voice_service.resume()
        st_resumed = voice_service.get_status()
        assert st_resumed["paused"] is False
        print("  [PASS] Resume control: VoiceService resumed")
        results["D2_PauseResume"] = "PASS"

        # 3. Broadcast mechanism
        events_received = []
        def test_broadcast(evt):
            events_received.append(evt)

        voice_service.set_broadcast_callback(test_broadcast)
        voice_service.broadcast_state("waiting", "Listening for 'Hey Maya'...")
        assert len(events_received) == 1
        assert events_received[0]["status"] == "waiting"
        print("  [PASS] Real-time state broadcasting verified")
        results["D3_Broadcasting"] = "PASS"

    except Exception as e:
        print(f"  [FAIL] VoiceService lifecycle: {e}")
        results["D_Lifecycle"] = f"FAIL: {e}"


if __name__ == "__main__":
    run_test_a()
    run_test_b()
    run_test_c()
    run_test_d()

    print("\n========================================")
    print("VERIFICATION SUMMARY")
    print("========================================")
    all_pass = all(v == "PASS" for v in results.values())
    for k, v in results.items():
        print(f"  {k}: {v}")
    print(f"\nFinal Result: {'ALL PASS' if all_pass else 'SOME FAILED'}")
