import sounddevice as sd
import numpy as np

print("\n--- Available Microphones ---")
devices = sd.query_devices()
input_devices = []

for i, dev in enumerate(devices):
    if dev['max_input_channels'] > 0:
        print(f"[{i}] {dev['name']}")
        input_devices.append(i)

try:
    choice = int(input("\nType the number of the mic you want to test, then press Enter: "))
except ValueError:
    print("Invalid choice.")
    exit()

fs = 16000
seconds = 4
print(f"\nRecording for {seconds} seconds using device [{choice}]... SPEAK NOW!")

recording = sd.rec(int(seconds * fs), samplerate=fs, channels=1, device=choice, dtype='float32')
sd.wait()

# Calculate volume
max_vol = np.max(np.abs(recording))
bar_length = int(max_vol * 50)

print("\n--- Volume Graph ---")
print("[" + "=" * bar_length + " " * (50 - bar_length) + "]")
print(f"Max Volume: {max_vol:.3f}")

if max_vol < 0.05:
    print("\n❌ SILENT or TOO QUIET. Try a different mic number.")
elif max_vol > 0.9:
    print("\n⚠️ VERY LOUD (clipping). Might sound distorted.")
else:
    print("\n✅ PERFECT VOLUME. Use this mic number in voice.py!")

print("\nPlaying back recording...")
sd.play(recording, fs)
sd.wait()
print("Playback finished.")