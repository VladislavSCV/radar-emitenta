import subprocess
from pathlib import Path

downloads = Path("/mnt/c/Users/vs/Downloads")
cands = []
for p in downloads.rglob("*.mp3"):
    if "хакатон" in p.name.lower() or "hackaton" in p.name.lower() or "инвест" in p.name.lower():
        cands.append(p)
    if "т инвест" in p.name.lower() or "т-инвест" in p.name.lower():
        cands.append(p)

# also any recent large mp3 in Telegram Desktop
td = downloads / "Telegram Desktop"
if td.is_dir():
    for p in td.glob("*.mp3"):
        cands.append(p)

# unique
seen = set()
uniq = []
for p in cands:
    s = str(p)
    if s not in seen:
        seen.add(s)
        uniq.append(p)

print("candidates:")
for p in uniq:
    print(p, p.stat().st_size)

if not uniq:
    # list telegram desktop
    if td.is_dir():
        print("telegram files:")
        for p in sorted(td.iterdir(), key=lambda x: -x.stat().st_mtime)[:30]:
            print(p.name, p.stat().st_size)
    raise SystemExit(1)

src = max(uniq, key=lambda p: p.stat().st_size)
print("using", src)

out = Path("/home/vs/SCIENCE/Business/tb/prototype/docs/_hackathon_audio.wav")
ff = Path("/home/vs/bin/ffmpeg")
cmd = [str(ff), "-y", "-i", str(src), "-ac", "1", "-ar", "16000", str(out)]
print("cmd", cmd)
r = subprocess.run(cmd, capture_output=True, text=True)
print("code", r.returncode)
if r.returncode != 0:
    print(r.stderr[-1000:])
else:
    print("wav", out, out.stat().st_size)
    # duration via ffprobe if exists
    fp = ff.parent / "ffprobe"
    if not fp.exists():
        # bundled next to static ffmpeg
        for p in Path("/tmp").rglob("ffprobe"):
            fp = p
            break
    if fp.exists():
        d = subprocess.run(
            [str(fp), "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(src)],
            capture_output=True,
            text=True,
        )
        print("duration_sec", d.stdout.strip())
