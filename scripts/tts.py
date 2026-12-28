"""Voice-over per segment met Kokoro + tijdlijn voor Remotion.
Gebruik: python scripts/tts.py episodes/ep001.json

Twee motoren:
- "kokoro" (PyTorch, in GitHub Actions): geeft per woord de exacte tijd terug,
  rechtstreeks uit het stemmodel. Captions lopen dan precies gelijk met de stem.
- "kokoro-onnx" (lokaal testen zonder internet): schat de woordtiming.
"""
import difflib, json, re, sys
from pathlib import Path
import numpy as np, soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
FPS = 30
SR = 24000
GAP = 0.06    # korte adempauze tussen zinnen: snel tempo
SPEED = 1.15  # spreeksnelheid
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def speak(text):
    """Tekst voor de stem: dubbelpunten en puntkomma's worden punten (anders gaat de toon
    omhoog alsof het een vraag is), en elke zin eindigt op een leesteken.
    De captions gebruiken de originele tekst; de woorden blijven gelijk."""
    t = re.sub(r"\s*[:;]\s*", ". ", text.strip())
    t = re.sub(r"\s+[-\u2013\u2014]\s+", ". ", t)
    if t and t[-1] not in ".!?":
        t += "."
    return t


def map_words(words, toks):
    """Koppel scriptwoorden aan (tekst, start, eind)-tokens via letters, robuust voor
    koppeltekens en leestekens. Geeft per woord (start, eind) of None."""
    tchars = []
    for text, s, e in toks:
        letters = norm(text)
        for k in range(len(letters)):
            tchars.append((letters[k], s + (e - s) * k / len(letters), s + (e - s) * (k + 1) / len(letters)))
    wstr, owner = "", []
    for i, w in enumerate(words):
        for c in norm(w):
            wstr += c
            owner.append(i)
    tstr = "".join(c for c, *_ in tchars)
    hit = [None] * len(words)
    for b in difflib.SequenceMatcher(None, wstr, tstr, autojunk=False).get_matching_blocks():
        for k in range(b.size):
            wi = owner[b.a + k]
            _, s, e = tchars[b.b + k]
            hit[wi] = (s, e) if hit[wi] is None else (min(hit[wi][0], s), max(hit[wi][1], e))
    return hit


def fill_gaps(times, lo, hi):
    """Woorden zonder tijd krijgen een plek tussen hun buren."""
    out = list(times)
    i = 0
    while i < len(out):
        if out[i] is not None:
            i += 1
            continue
        j = i
        while j < len(out) and out[j] is None:
            j += 1
        a = out[i - 1][1] if i > 0 else lo
        b = out[j][0] if j < len(out) else hi
        for k in range(i, j):
            out[k] = (a + (b - a) * (k - i) / (j - i), a + (b - a) * (k - i + 1) / (j - i))
        i = j
    return out


def engine_torch(voice):
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="a")

    def say(text, v=None, speed=None):
        audio, toks, off = [], [], 0.0
        for r in pipe(text, voice=v or voice, speed=speed or SPEED):
            a = r.audio.numpy().astype(np.float32)
            for t in r.tokens or []:
                if t.start_ts is not None and t.end_ts is not None and norm(t.text):
                    toks.append((t.text, off + t.start_ts, off + t.end_ts))
            audio.append(a)
            off += len(a) / SR
        return np.concatenate(audio), toks
    return say, "tts"


def engine_onnx(voice):
    from kokoro_onnx import Kokoro
    k = Kokoro(str(ROOT / "models/kokoro-v1.0.onnx"), str(ROOT / "models/voices-v1.0.bin"))

    def say(text, v=None, speed=None):
        if v and "_" not in v:  # een Qwen-stem ("Ryan", "Aiden+5") bestaat hier niet
            v = "af_bella" if "+" in v else "bm_george" if "-" in v else "am_onyx"
        samples, _ = k.create(text, voice=v or voice, speed=speed or SPEED, lang="en-us")
        words = text.split()
        weights = [len(norm(w)) + 2 for w in words]
        dur, acc, toks = len(samples) / SR - 0.08, 0.03, []
        for w, wg in zip(words, weights):
            d = dur * wg / sum(weights)
            toks.append((w, acc, acc + d))
            acc += d
        return samples.astype(np.float32), toks
    return say, False


def engine_chatterbox(cast=None):
    """Expressieve stem (Chatterbox, MIT-licentie). Geen woordtiming uit het model: align.py zet die daarna met Whisper.
    Personages (cast): Chatterbox neemt de klankkleur over van een korte voorbeeldzin die Kokoro met de stem van dat
    personage uitspreekt. Zo heeft elk land een eigen stem, maar met de natuurlijke intonatie van Chatterbox."""
    import os, torch, torchaudio
    from chatterbox.tts import ChatterboxTTS
    m = ChatterboxTTS.from_pretrained(device="cpu")
    ex = float(os.environ.get("VOICE_EXAGGERATION", "0.65"))
    refs = {}
    if cast:
        from kokoro_onnx import Kokoro
        k = Kokoro(str(ROOT / "models/kokoro-v1.0.onnx"), str(ROOT / "models/voices-v1.0.bin"))
        line = ("Oh, you think you are better than me? Ha! Listen to this. I have got something "
                "that will blow your mind, and honestly, you are not going to like it.")
        for c in cast.values():
            v = c.get("voice")
            if v and v not in refs:
                a, _ = k.create(line, voice=v, speed=1.0, lang="en-us")
                path = f"/tmp/ref_{v}.wav"
                sf.write(path, a.astype(np.float32), SR)
                refs[v] = path

    def say(text, v=None, speed=None, mood=None):
        e = MOOD_EX.get(mood, ex) if mood else ex
        kw = {"audio_prompt_path": refs[v]} if v in refs else {}
        wav = m.generate(text, exaggeration=e, cfg_weight=0.35 if mood else 0.4, **kw)
        if m.sr != SR:
            wav = torchaudio.functional.resample(wav, m.sr, SR)
        return trim_and_guess(wav.squeeze().numpy().astype(np.float32), text)
    return say, False


def trim_and_guess(a, text):
    """Stilte voor en na de zin weg, plus een ruwe woordtiming (align.py maakt die daarna exact)."""
    on = np.where(np.abs(a) > 0.02)[0]
    if len(on):
        a = a[max(0, on[0] - int(0.03 * SR)): on[-1] + int(0.08 * SR)]
    words = text.split()
    weights = [len(norm(w)) + 2 for w in words]
    dur, acc, toks = len(a) / SR - 0.05, 0.02, []
    for w, wg in zip(words, weights):
        d = dur * wg / sum(weights)
        toks.append((w, acc, acc + d)); acc += d
    return a, toks


def tighten(a, keep=0.2):
    """Qwen laat soms een seconde stilte vallen binnen een zin: elke stilte wordt hoogstens `keep` seconden (tempo houdt kijkers vast)."""
    hop = SR // 100
    n = len(a) // hop
    level = np.sqrt(np.mean(a[: n * hop].reshape(n, hop) ** 2, axis=1))
    quiet = level < 0.05 * np.percentile(level, 95)
    out, i = [], 0
    while i < n:
        j = i
        while j < n and quiet[j] == quiet[i]:
            j += 1
        part = a[i * hop: j * hop]
        half = int(keep * SR / 2)
        if quiet[i] and len(part) > 2 * half:   # begin en einde van de stilte blijven, met een zachte overgang ertussen
            f = np.linspace(1, 0, half)
            part = np.concatenate([part[:half] * f, part[-half:] * f[::-1]])
        out.append(part)
        i = j
    return np.concatenate([*out, a[n * hop:]]).astype(np.float32)


def stretch(a, rate):
    """Sneller praten zonder hogere stem (WSOLA): plak overlappende stukjes op de plek waar de golven het best passen."""
    if abs(rate - 1) < 0.01:
        return a
    n, seek = 960, 240                     # vensters van 40 ms, 10 ms zoekruimte
    hop, win = n // 2, np.hanning(n)
    a = np.concatenate([np.zeros(seek), a, np.zeros(n + 2 * seek)])
    steps = int((len(a) - n - 3 * seek) / (hop * rate))
    out, pos = np.zeros(steps * hop + n), seek
    for k in range(steps):
        want = int(seek + k * hop * rate)
        if k:
            tail = a[pos + hop: pos + hop + n]
            span = a[want - seek: want + seek + n]
            pos = want - seek + int(np.argmax(np.correlate(span, tail, mode="valid")))
        out[k * hop: k * hop + n] += a[pos: pos + n] * win
    return out.astype(np.float32)


# Hoe een personage een zin moet zeggen (Qwen3-TTS krijgt dit als regieaanwijzing).
QWEN_MOOD = {
    "neutral": "A cartoon character speaking naturally, playful and clear.",
    "angry": "A furious cartoon character shouting, short and loud.",
    "sad": "A tiny sad cartoon character, close to tears, small trembling voice.",
    "happy": "An excited cartoon character with a big smile, bright and fast.",
    "smug": "A very smug cartoon character, slow, teasing and overconfident.",
    "shocked": "A shocked, nervous cartoon character, voice going up.",
}


def engine_qwen(ep):
    """Qwen3-TTS (Apache 2.0): je zegt in gewone taal hoe de stem moet klinken. Aiden is de vaste verteller (keuze van Arno, 2026-12-22).
    `voice_style` = regie voor de verteller, `tempo` = snelheid. Stem van een personage: "Ryan", of "Aiden+4" voor 4 halve tonen hoger.
    `tone` in props = regie voor precies die zin ("whispers, as if sharing a secret")."""
    import os, torch
    from qwen_tts import Qwen3TTSModel
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice", device_map="cpu", dtype=torch.float32)
    narrator = os.environ.get("QWEN_SPEAKER", "Aiden")
    style = os.environ.get("QWEN_STYLE") or ep.get("voice_style", "A funny best friend telling a crazy true story at a bar. Casual, amused, big ups and downs in pitch, almost laughing at the absurd parts.")
    tempo = float(ep.get("tempo", 1.18))
    cast = {c.get("voice") for c in ep.get("cast", [])}

    def say(text, v=None, speed=None, mood=None, tone=None):
        actor = v if v in cast else None
        speaker, up = re.fullmatch(r"([A-Za-z_]+)([+-]\d+)?", actor or narrator).groups()
        torch.manual_seed(7)
        wavs, sr = m.generate_custom_voice(text=text, language="English", speaker=speaker, instruct=" ".join(filter(None, [QWEN_MOOD.get(mood, QWEN_MOOD["neutral"]) if actor else style, tone])))
        a = np.asarray(wavs[0], dtype=np.float32)
        k = 2 ** (float(up or 0) / 12)     # hoger EN sneller, zoals een tekenfilmstem
        a = np.interp(np.arange(0, len(a), k * sr / SR), np.arange(len(a)), a).astype(np.float32)
        return trim_and_guess(tighten(stretch(a, 1.0 if actor else tempo)), text)
    return say, False


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


def gemini_line(text, style, key, voice="Fenrir"):
    """Eén zin van Google Gemini TTS (gratis laag). De regie gaat in `style`, nooit in de tekst: die wordt letterlijk voorgelezen."""
    import base64, io, os, time, urllib.error, urllib.request
    body = {"model": os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts"),
            "input": [{"type": "user_input", "content": [{"type": "text", "text": text, "annotations": [{"type": "speech_metadata", "style": style}]}]}],
            "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": voice}]}}
    for wait in (20, 65, None):  # 429 = even te veel per minuut; 5xx of netwerk = opnieuw proberen
        try:
            req = urllib.request.Request(GEMINI_URL, json.dumps(body).encode(), {"x-goog-api-key": key, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as r:
                steps = json.load(r).get("steps", [])
            data = [c["data"] for st in steps if st.get("type") == "model_output" for c in st.get("content", []) if c.get("type") == "audio"]
            if not data:
                raise ValueError("geen geluid in het antwoord")
            a, sr = sf.read(io.BytesIO(base64.b64decode(data[-1])), dtype="float32", always_2d=True)
            a = a.mean(axis=1)
            return a if sr == SR else np.interp(np.arange(0, len(a), sr / SR), np.arange(len(a)), a).astype(np.float32)
        except urllib.error.HTTPError as e:
            if wait is None or (e.code != 429 and e.code < 500):
                raise RuntimeError(f"Gemini gaf fout {e.code}: {e.read()[:300].decode(errors='replace')}") from None
        except (OSError, ValueError):
            if wait is None:
                raise
        time.sleep(wait)


def engine_gemini(ep):
    """Fenrir van Google (test, gevraagd door Arno op 2026-12-28). Maakt eerst alle vertelzinnen: lukt er één niet, dan volgt een fout en
    spreekt Aiden de hele video in, zodat er nooit twee vertellers in één video zitten. Personages houden hun Qwen-stem."""
    import os
    key = os.environ["GEMINI_API_KEY"].strip()
    style = os.environ.get("GEMINI_STYLE") or ep.get("fenrir_style", "Excited, warm storyteller. Fast and lively, without long pauses.")
    tempo = float(ep.get("fenrir_tempo", 1.08))
    cast = {c["id"]: c.get("voice") for c in ep.get("cast", [])}
    made = {}
    for s in ep["segments"]:
        props = s.get("props") or {}
        k = (speak(s["text"]), props.get("tone"))
        if props.get("who") in cast or k in made:
            continue
        a = gemini_line(k[0], " ".join(filter(None, [style, k[1]])), key)
        sec, words = len(a) / SR, len(k[0].split())
        if not np.abs(a).max() > 0.02 or not 0.1 * words < sec < 3 + 1.2 * words:
            raise ValueError(f"vreemde opname ({sec:.1f} s voor {words} woorden)")
        made[k] = a
    actors = engine_qwen(ep)[0] if any((s.get("props") or {}).get("who") in cast for s in ep["segments"]) else None

    def say(text, v=None, speed=None, mood=None, tone=None):
        if (text, tone) not in made:
            return actors(text, v, speed, mood, tone)
        return trim_and_guess(tighten(stretch(made[text, tone], tempo)), text)
    return say, False


def wants_fenrir(ep):
    """Fenrir op alle torens (stack3d) en op elke aflevering met "narrator": "fenrir", zolang de sleutel er is. "narrator": "aiden" zet hem uit."""
    import os
    return bool(os.environ.get("GEMINI_API_KEY", "").strip()) and ep.get("narrator", "fenrir" if ep.get("format") == "stack3d" else "aiden") == "fenrir"


# Hoe uitgesproken de emotie klinkt per stemming (Chatterbox exaggeration).
MOOD_EX = {"neutral": 0.5, "happy": 0.7, "smug": 0.6, "angry": 0.85, "shocked": 0.9, "sad": 0.45}


def loud(x, target=0.2, ceiling=0.72):
    """Maak de stem zo luid als andere Shorts (ca. -16 LUFS; ze stond op -22, half zo luid).
    Eerst versterken tot een vaste gemiddelde sterkte, daarna een begrenzer die pieken zacht terugneemt in plaats van ze af te kappen."""
    from numpy.lib.stride_tricks import sliding_window_view
    active = x[np.abs(x) > 0.01]
    if not len(active):
        return x
    # Klankkleur van een radiostem: gerommel onder 75 Hz weg, wat warmte rond 180 Hz, helderheid boven 4 kHz.
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    db = -24 / (1 + (fr / 75) ** 4) + 2.0 * np.exp(-((np.log2(np.maximum(fr, 1) / 180)) ** 2) / 0.5) + 4.0 / (1 + (4200 / np.maximum(fr, 1)) ** 3) - 2.5 * np.exp(-((np.log2(np.maximum(fr, 1) / 500)) ** 2) / 0.4)
    x = np.fft.irfft(X * 10 ** (db / 20), len(x))
    # Zachte compressie: stille lettergrepen komen omhoog, zodat elk woord verstaanbaar is op een telefoon.
    w = int(SR * 0.02)
    level = np.sqrt(np.convolve(x ** 2, np.ones(w) / w, mode="same")) + 1e-6
    ref = np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2))
    x = x * np.clip((level / ref) ** -0.35, 0.5, 2.2)
    active = x[np.abs(x) > 0.01]
    y = x * (target / np.sqrt(np.mean(active ** 2)))
    win = int(SR * 0.006)
    pad = np.pad(np.abs(y), (win, win), mode="edge")
    env = sliding_window_view(pad, 2 * win + 1).max(axis=1)          # hoogste piek in de buurt (kijkt ook vooruit)
    gain = np.minimum(1.0, ceiling / np.maximum(env, 1e-9))
    gain = np.convolve(np.pad(gain, (win, win), mode="edge"), np.ones(2 * win + 1) / (2 * win + 1), mode="valid")  # vloeiend
    return np.clip(y * gain, -ceiling, ceiling).astype(np.float32)


FIT_SECONDS = 15.0


def place_fixed(ep, say):
    """Format fit: het beeld bepaalt de timing. Elke zin begint op zijn eigen seconde (`start`), of zodra de vorige klaar is.
    Zo is de versie zonder stem (`say` is None) verder precies gelijk aan die met stem."""
    parts, segs, end = [], [], 0.0
    for s in ep["segments"]:
        words = s["text"].split()
        samples, toks = say(s) if say else (np.zeros(int(SR * 0.35 * len(words)), dtype=np.float32), [])
        t, dur = max(float(s["start"]), end + 0.08), len(samples) / SR
        times = fill_gaps(map_words(words, toks), 0.0, dur)
        segs.append({**s, "start": round(t, 3), "end": round(t + dur, 3), "words": [{"word": w, "start": round(t + a, 3), "end": round(t + b, 3)} for w, (a, b) in zip(words, times)]})
        parts.append((t, samples)); end = t + dur
    total = max(FIT_SECONDS, end + 0.3)
    audio = np.zeros(int(SR * total), dtype=np.float32)
    for t, samples in parts:
        audio[int(t * SR): int(t * SR) + len(samples)] += samples
    (ROOT / "public").mkdir(exist_ok=True)
    sf.write(ROOT / "public/voice.wav", loud(audio), SR)
    timeline = {**ep, "segments": segs, "durationInFrames": int(total * FPS), "fps": FPS, "aligned": False if say else "tts"}
    (ROOT / "src/timeline.json").write_text(json.dumps(timeline, indent=1))
    print(f"{len(segs)} zinnen, {total:.1f} s, {'met' if say else 'zonder'} stem")


def main():
    ep = json.loads(Path(sys.argv[1]).read_text())
    if ep.get("format") == "story3d":  # vaste groep: stem, vlag en kenmerk komen uit data/cast.json
        fixed = json.loads((ROOT / "data/cast.json").read_text())
        ep["cast"] = [{**fixed.get(c["id"], {}), **c} for c in ep["cast"]]
    if ep.get("voiceless"):  # format fit zonder stem: alleen muziek en geluidseffecten, dus geen stemmodel laden
        return place_fixed(ep, None)
    voice = ep.get("voice", "af_heart")
    if ep.get("format") == "fit":  # de reeks heeft een vaste stem: Fenrir (Kokoro, keuze van Arno, 2026-12-27), wat VOICE_ENGINE ook zegt
        say, _ = engine_onnx(voice)
        print(f"motor: kokoro-onnx ({voice})")
        return place_fixed(ep, lambda s: say(speak(s["text"])))
    import os
    engine = os.environ.get("VOICE_ENGINE") or ep.get("voice_engine", "kokoro")
    # Personages (format chat) hebben elk een eigen stem: dat kan alleen Kokoro.
    cast = {c["id"]: c for c in ep.get("cast", [])}
    say, narrator = None, engine
    if engine == "qwen" and wants_fenrir(ep):
      try:
        say, aligned = engine_gemini(ep)
        narrator = "fenrir"
        print("motor: Fenrir van Google Gemini (timing via Whisper)")
      except Exception as e:  # noqa: BLE001  daglimiet, sleutel of storing: Aiden neemt de hele video over
        print(f"::warning::Fenrir lukte niet, Aiden spreekt deze video in. {e}")
    if say:
        pass
    elif engine == "qwen":
      try:
        say, aligned = engine_qwen(ep)
        narrator = "aiden"
        print("motor: qwen3-tts (timing via Whisper)")
      except Exception:  # noqa: BLE001  model niet te downloaden: liever de oude stem dan geen video
        import traceback
        traceback.print_exc()
        say, aligned = engine_onnx("am_michael")
        narrator = "kokoro"
        print("motor: kokoro-onnx (terugval; qwen lukte niet)")
    elif engine == "chatterbox":
      try:
        say, aligned = engine_chatterbox(cast)
        print("motor: chatterbox (expressief; timing via Whisper)")
      except Exception:  # noqa: BLE001  liever een video met de oude stem dan geen video
        import traceback
        traceback.print_exc()
        say, aligned = engine_onnx(voice)
        print("motor: kokoro-onnx (terugval; chatterbox lukte niet)")
    else:
      try:
        say, aligned = engine_torch(voice)
        print("motor: kokoro (exacte woordtiming)")
      except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        if os.environ.get("REQUIRE_EXACT_TIMING"):
            raise SystemExit(f"Exacte woordtiming niet beschikbaar: {e}")
        say, aligned = engine_onnx(voice)
        print("motor: kokoro-onnx (geschatte woordtiming)")

    t = 0.05
    audio = [np.zeros(int(SR * t), dtype=np.float32)]
    segs = []
    for s in ep["segments"]:
        who = cast.get((s.get("props") or {}).get("who"), {})
        mood = (s.get("props") or {}).get("mood") if cast else None
        if isinstance(mood, dict):  # story3d: stemming per personage
            mood = mood.get(who.get("id"))
        try:
            tone = {"tone": s["props"]["tone"]} if engine == "qwen" and (s.get("props") or {}).get("tone") else {}
            samples, toks = say(speak(s["text"]), who.get("voice"), who.get("speed"), mood, **tone)
        except TypeError:  # Kokoro kent geen stemming
            samples, toks = say(speak(s["text"]), who.get("voice"), who.get("speed"))
        dur = len(samples) / SR
        words = s["text"].split()
        times = fill_gaps(map_words(words, toks), 0.0, dur)
        wt = [{"word": w, "start": round(t + a, 3), "end": round(t + b, 3)} for w, (a, b) in zip(words, times)]
        segs.append({**s, "start": round(t, 3), "end": round(t + dur, 3), "words": wt})
        gap = float(ep.get("gap", GAP)) + float(s.get("props", {}).get("pause", 0))
        if ep.get("format") == "chat" and s is ep["segments"][-2]:
            gap += 0.3  # even stilte voor de slotvraag, zodat die apart binnenkomt  # pause = denktijd (stilte) na dit segment
        audio += [samples, np.zeros(int(SR * gap), dtype=np.float32)]
        t += dur + gap

    audio.append(np.zeros(int(SR * 0.6), dtype=np.float32))
    t += 0.6
    (ROOT / "public").mkdir(exist_ok=True)
    sf.write(ROOT / "public/voice.wav", loud(np.concatenate(audio)), SR)
    timeline = {k2: v for k2, v in ep.items() if k2 != "segments"}
    timeline.update({"segments": segs, "durationInFrames": int(t * FPS) + 1, "fps": FPS, "aligned": aligned, "narrator": narrator})
    (ROOT / "src/timeline.json").write_text(json.dumps(timeline, indent=1))
    print(f"{len(segs)} segmenten, {t:.1f} s")


if __name__ == "__main__":
    main()
