"""Haalt spannende muziek van Kevin MacLeod (CC BY 4.0) voor verhaal-Shorts, knipt op 60 s en zet het volume gelijk (-18 LUFS).
Schrijft public/music/<naam>.mp3 en voegt ze toe aan src/music.json met "mood": "tense"."""
import json, re, subprocess, sys
from pathlib import Path
import requests

H = {"User-Agent": "MoneyMappedVideobot/1.0 (educational shorts; contact via GitHub)"}
titles = sys.argv[1:] or ["Hitman", "Interloper", "Crypto", "Volatile Reaction", "Darkling", "Impact Prelude", "Clash Defiant",
                          "Mistake the Getaway", "Unanswered Questions", "Lightless Dawn", "Curiosity", "Dark Walk", "Long Note Four"]
tracks = json.loads(Path("src/music.json").read_text())
have = {t["file"] for t in tracks}
for t in titles:
    slug = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    if slug in have:
        continue
    r = requests.get("https://incompetech.com/music/royalty-free/mp3-royaltyfree/" + requests.utils.quote(t) + ".mp3", headers=H, timeout=60)
    if r.status_code != 200 or len(r.content) < 100000:
        print("niet gevonden:", t, r.status_code); continue
    raw = Path(f"/tmp/{slug}.mp3"); raw.write_bytes(r.content)
    out = Path(f"public/music/{slug}.mp3")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(raw), "-t", "60", "-af", "loudnorm=I=-18:TP=-2,afade=t=out:st=57:d=3",
                    "-ac", "2", "-b:a", "128k", str(out)], check=True)
    tracks.append({"file": slug, "title": t, "mood": "tense"}); print("ok:", t, out.stat().st_size)
Path("src/music.json").write_text(json.dumps(tracks, indent=1, ensure_ascii=False) + "\n")
