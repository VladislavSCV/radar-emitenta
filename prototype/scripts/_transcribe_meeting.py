import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

wav_path = Path(__file__).resolve().parents[1] / "docs" / "_hackathon_audio.wav"
out = Path(__file__).resolve().parents[1] / "docs" / "hackathon_meeting_transcript.md"

print("wav", wav_path, "size", wav_path.stat().st_size)
with wave.open(str(wav_path), "rb") as w:
    assert w.getnchannels() == 1
    assert w.getsampwidth() == 2
    sr = w.getframerate()
    frames = w.readframes(w.getnframes())
audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
print("sr", sr, "samples", len(audio), "min", round(len(audio) / sr / 60, 1))

model = WhisperModel("small", device="cpu", compute_type="int8")
segments, info = model.transcribe(audio, language="ru", vad_filter=True)
print("lang", info.language, "prob", info.language_probability)

chunks = []
for s in segments:
    line = f"[{s.start/60:05.1f}–{s.end/60:05.1f}] {s.text.strip()}"
    chunks.append(line)
    if len(chunks) % 25 == 0:
        print("progress", len(chunks), line[:120], flush=True)

text = "\n".join(chunks)
out.write_text("# Расшифровка встречи хакатона (mp3)\n\n" + text + "\n", encoding="utf-8")
print("DONE lines", len(chunks), "chars", len(text), "->", out)
