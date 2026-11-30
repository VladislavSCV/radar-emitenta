"""Transcribe hackathon mp3 if whisper/ffmpeg available."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

src = Path("/mnt/c/Users/vs/Downloads/Telegram Desktop/хакатон т инвест.mp3")
out_dir = Path(__file__).resolve().parents[1] / "docs"
out_dir.mkdir(parents=True, exist_ok=True)
wav = out_dir / "_hackathon_audio.wav"
txt = out_dir / "hackathon_meeting_transcript.md"

print("exists", src.exists(), "size", src.stat().st_size if src.exists() else 0)

# find tools
for name in ("whisper", "whisper.cpp", "ffmpeg", "ffprobe"):
    print(name, shutil.which(name))

# try openai-whisper python
try:
    import whisper  # noqa: F401
    print("python whisper: yes")
except Exception as e:
    print("python whisper:", e)

# convert to wav mono 16k for smaller processing
ffmpeg = shutil.which("ffmpeg")
if not ffmpeg:
    # common windows/wsl paths
    for p in ("/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if Path(p).exists():
            ffmpeg = p
            break

if not src.exists():
    sys.exit("mp3 not found")

if ffmpeg:
    cmd = [ffmpeg, "-y", "-i", str(src), "-ac", "1", "-ar", "16000", str(wav)]
    print("running", " ".join(cmd[:4]), "...")
    r = subprocess.run(cmd, capture_output=True, text=True)
    print("ffmpeg code", r.returncode)
    if r.returncode != 0:
        print(r.stderr[-800:])
else:
    print("no ffmpeg")

# try faster path: openai whisper CLI or module
def try_whisper_module() -> str | None:
    try:
        import whisper
    except Exception:
        return None
    model = whisper.load_model("base")
    result = model.transcribe(str(wav if wav.exists() else src), language="ru")
    return (result.get("text") or "").strip()


def try_whisper_cli() -> str | None:
    w = shutil.which("whisper")
    if not w:
        return None
    target = str(wav if wav.exists() else src)
    outp = out_dir / "_whisper_out"
    outp.mkdir(exist_ok=True)
    cmd = [w, target, "--language", "ru", "--model", "base", "--output_dir", str(outp), "--output_format", "txt"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print("whisper cli", r.returncode)
    if r.returncode != 0:
        print(r.stderr[-500:])
        return None
    files = list(outp.glob("*.txt"))
    if not files:
        return None
    return files[0].read_text(encoding="utf-8").strip()


text = try_whisper_cli() or try_whisper_module()
if not text:
    # last resort: pip install openai-whisper is heavy; try speech_recognition? unlikely
    print("NO_TRANSCRIPT")
    sys.exit(2)

txt.write_text(
    "# Расшифровка: хакатон т инвест.mp3\n\n" + text + "\n",
    encoding="utf-8",
)
print("wrote", txt)
print("chars", len(text))
print(text[:2000])
