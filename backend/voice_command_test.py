
import speech_recognition as sr
import sounddevice as sd
import numpy as np
import pyttsx3

SAMPLE_RATE = 16000
RECORD_SECONDS = 7
MICROPHONE_DEVICE = 1

recognizer = sr.Recognizer()
recognizer.dynamic_energy_threshold = True
recognizer.pause_threshold = 0.8


def speak(message):
    print("VA Assist:", message)

    engine = pyttsx3.init()
    engine.setProperty("rate", 170)
    engine.say(message)
    engine.runAndWait()
    engine.stop()


def listen_for_command():
    print("\nPreparing microphone...")
    try:
        # Record a little room noise to help set the noise threshold.
        noise = sd.rec(
            int(1.0 * SAMPLE_RATE),
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="int16",
            device=MICROPHONE_DEVICE,
        )
        sd.wait()

        noise_audio = sr.AudioData(
            noise.reshape(-1).tobytes(),
            SAMPLE_RATE,
            2,
        )
        recognizer.energy_threshold = max(
            100,
            recognizer.energy_threshold,
        )

        print(f"Speak clearly now ({RECORD_SECONDS} seconds)...")

        recording = sd.rec(
            int(RECORD_SECONDS * SAMPLE_RATE),
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="int16",
            device=MICROPHONE_DEVICE,
        )
        sd.wait()

        audio_data = sr.AudioData(
            recording.reshape(-1).tobytes(),
            SAMPLE_RATE,
            2,
        )

        print("Recognizing speech...")
        command = recognizer.recognize_google(
            audio_data,
            language="en-US",
        )

        command = command.strip()
        print("Recognized command:", command)
        speak(f"I heard: {command}")

        return command

    except sr.UnknownValueError:
        print("Speech was recorded, but could not be understood.")
        speak("Sorry, please try again.")

    except sr.RequestError as error:
        print("Google speech recognition error:", error)
        speak("Speech recognition service is unavailable.")

    except Exception as error:
        print("Microphone or recognition error:", repr(error))
        speak("Something went wrong.")

    return None


if __name__ == "__main__":
    speak("Voice command test is ready.")

    while True:
        answer = input(
            "\nPress Enter to speak, or type q to quit: "
        ).strip().lower()

        if answer == "q":
            print("Voice command test stopped.")
            break

        listen_for_command()
