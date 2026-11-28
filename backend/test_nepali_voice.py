
import sys
from pathlib import Path

TTS_PROJECT = Path(__file__).resolve().parent / "nepanglish-tts"

if not (TTS_PROJECT / "nepali_tts" / "__init__.py").exists():
    raise FileNotFoundError(
        f"Cannot find nepali_tts package in: {TTS_PROJECT}"
    )

sys.path.insert(0, str(TTS_PROJECT))

from nepali_tts import speak


def main():
    print("VA Assist - Nepali TTS Test")
    print("Enter a sentence to hear the Nepali voice.")
    print("Type quit to exit.")

    while True:
        text = input("\nText: ").strip()

        if text.lower() == "quit":
            break

        if not text:
            continue

        try:
            speak(text)
            print("Speech function completed.")
        except Exception as error:
            print(f"Speech error: {type(error).__name__}: {error}")


if __name__ == "__main__":
    main()
