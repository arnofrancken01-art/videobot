"""Oproep op het einde van elke Short: "Play the free country game! Link in bio." (gevraagd door Arno, 30 december 2026)
Gebruik: python scripts/oproep.py out/video.mp4 episodes/h014.json   (past de video zelf aan)

Het laatste beeld blijft staan, de kaart public/oproep/kaart.png schuift erover en de vaste stem public/oproep/stem.mp3 zegt de zin.
De kaart komt uit lab/oproep.html (1080 x 1920, doorzichtig). De stem is gemaakt met VoxCPM2 (Apache 2.0), gratis en op de Mac van Arno.
Niet bij `fit` (die test moet gelijk blijven) en niet bij lange video's: zie config/oproep.json.
Lukt het niet, dan blijft de video zoals hij was: een video zonder oproep is beter dan geen video."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def probe(path, entries, stream=None):
    cmd = ["ffprobe", "-v", "error", *(["-select_streams", stream] if stream else []), "-show_entries", entries, "-of", "json", str(path)]
    return json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout)


def main(video, episode):
    conf = json.loads((ROOT / "config/oproep.json").read_text())
    ep = json.loads(Path(episode).read_text())
    if not conf["aan"] or ep.get("format") in conf["niet_bij"] or Path(episode).parent.name == "long":
        return print("oproep: overgeslagen")
    card, voice = ROOT / "public/oproep/kaart.png", ROOT / "public/oproep/stem.mp3"
    v = probe(video, "stream=width,height,r_frame_rate,duration", "v:0")["streams"][0]
    t, extra = float(v["duration"]), float(probe(voice, "format=duration")["format"]["duration"]) + 0.35
    ms = int((t + 0.12) * 1000)
    graph = (f"[0:v]tpad=stop_mode=clone:stop_duration={extra}[b];[1:v]scale={v['width']}:{v['height']}[k];"
             f"[b][k]overlay=x=0:y='if(lt(t,{t}+0.2),H*pow(1-(t-{t})/0.2,2),0)':enabled='gte(t,{t})',format=yuv420p[v];".replace("enabled", "enable") +
             f"[0:a]aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={t + extra}[a];"
             f"[2:a]aresample=48000,adelay={ms}:all=1[s];[a][s]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:level=0[m]")
    out = Path(video).with_suffix(".oproep.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-loop", "1", "-framerate", v["r_frame_rate"], "-i", str(card), "-i", str(voice), "-filter_complex", graph,
                    "-map", "[v]", "-map", "[m]", "-t", f"{t + extra:.3f}", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)
    got = float(probe(out, "format=duration")["format"]["duration"])
    if abs(got - t - extra) > 0.3:
        raise SystemExit(f"oproep: lengte klopt niet ({got:.2f} s)")
    out.replace(video)
    print(f"oproep: {extra:.1f} s toegevoegd, nu {got:.1f} s")


if __name__ == "__main__":
    main(*sys.argv[1:3])
