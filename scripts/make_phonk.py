"""Eigen phonk (130 bpm) op maat van de maanvideo: geen licentie nodig. Schrijft public/music/moon-phonk.mp3.
De klappen van de muziek vallen op dezelfde tijden als de landen in scripts/moon.py."""
import subprocess, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import moon

SR, B = 44100, 60 / moon.BPM
S16, D1, D2 = B / 4, moon.GROOT["USA"], moon.BOTST
N = int(SR * (moon.DUUR + 1))
rng = np.random.default_rng(5)
tt = lambda d: np.arange(int(SR * d)) / SR
hz = lambda n: 440 * 2 ** ((n - 69) / 12)


def filt(x, lo=None, hi=None):
    X, fr = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / SR)
    if hi: X = X / (1 + (fr / hi) ** 4)
    if lo: X = X * (1 - 1 / (1 + (fr / lo) ** 4))
    return np.fft.irfft(X, len(x))


def square(f, t):  # bandbeperkt, zodat het niet kraakt
    return sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, int(min(30, 15000 / f)) + 1, 2))


def cowbell(n, d=.34):
    t = tt(d); f = hz(n)
    x = square(f, t) + .55 * square(f * 1.4815, t)
    env = .65 * np.exp(-t * 34) + .35 * np.exp(-t * 9)
    return np.tanh(1.8 * filt(x * env, 350, 7500)) * np.minimum(1, (d - t) / .02)


def bass(n, d):  # 808: korte tik, glijdt naar de toon, hard vervormd
    t = tt(d); f = hz(n)
    ph = 2 * np.pi * np.cumsum(f * (1 + 2.6 * np.exp(-t * 34))) / SR
    x = np.tanh(3.6 * np.sin(ph) * np.exp(-t * 2.4))
    x = filt(x, 28, 2600) + .9 * filt(np.tanh(2.5 * x), 260, 3000)   # grom die een gsm-speaker ook laat horen
    return x * np.minimum(1, t / .002) * np.minimum(1, (d - t) / .015)


t = tt(.26); KICK = np.tanh(3 * np.sin(2 * np.pi * np.cumsum(46 + 190 * np.exp(-t * 36)) / SR) * np.exp(-t * 11))
t = tt(.22); w = rng.standard_normal(len(t)); CLAP = filt(w * (np.exp(-t * 24) + .6 * (np.exp(-((t - .012) / .004) ** 2) + np.exp(-((t - .024) / .004) ** 2))), 900, 8500)
t = tt(.05); HAT = filt(rng.standard_normal(len(t)), 7500) * np.exp(-t * 90)
t = tt(.17); OPEN = filt(rng.standard_normal(len(t)), 6500) * np.exp(-t * 20)
t = tt(1.6); CRASH = filt(rng.standard_normal(len(t)), 3500) * np.exp(-t * 3)

drums, low, bells, fx = (np.zeros(N) for _ in range(4))
duck = np.ones(N)


def add(bus, x, at, g=1.):
    i = max(0, int(at * SR)); x = x[:N - i]; bus[i:i + len(x)] += x * g


ROOT = [30, 30, 31, 28]                                # fis, fis, g, e
KICKS, CLAPS = [0, 3, 6, 10, 13], [4, 12]
MEL = [[66, None, 66, 69, None, 66, None, 64, 66, None, 73, None, 72, 69, None, 66],   # vraag
       [66, None, 66, 69, None, 66, None, 64, 61, None, 64, None, 66, None, 66, None],
       [67, None, 67, 71, None, 67, None, 66, 67, None, 74, None, 73, 71, None, 67],
       [64, None, 64, 67, None, 71, None, 69, 67, None, 66, None, 64, 62, 61, None]]


def bar(t0, k, stop, full=True, oct=0):
    for s in range(16):
        at = t0 + s * S16
        if at >= stop - 1e-6: return
        n = MEL[k % 4][s]
        if n: add(bells, cowbell(n + oct), at, .80 if s % 4 == 0 else .64)
        if not full: continue
        if s in KICKS:
            add(drums, KICK, at, .62); nxt = next((q for q in KICKS if q > s), 16)
            add(low, bass(ROOT[k % 4] + 12 * 0, min((nxt - s) * S16, stop - at)), at, .26)
            i = int(at * SR); e = np.linspace(.35, 1, int(SR * .11)); j = min(N, i + len(e)); duck[i:j] = np.minimum(duck[i:j], e[:j - i])
        if s in CLAPS: add(drums, CLAP, at, .5)
        if s % 4 == 2: add(drums, OPEN, at, .17)
        elif s % 2 == 0 or s in (7, 15): add(drums, HAT, at, .13)


bar4 = 4 * B
# aanloop: alleen koebellen, dof, met een roffel naar de eerste klap
for k in (-2, -1): bar(D1 + k * bar4, k, D1, full=False)
i0 = int(D1 * SR); bells[:i0] = .55 * filt(bells[:i0], None, 1500) + .45 * bells[:i0] * np.linspace(0, 1, i0) ** 2
for s in range(16):
    at = D1 - (16 - s) * S16 / 1
    if at > 0 and s < 15: add(drums, CLAP, at, .05 + .02 * s)


def riser(a, b, g):
    n = int((b - a) * SR); u = np.linspace(0, 1, n); x = rng.standard_normal(n)
    x = filt(x, 1200, 9000) * u ** 2.2 + .35 * np.sin(2 * np.pi * np.cumsum(180 * 2 ** (u * 2.6)) / SR) * u ** 2; add(fx, x, a, g)


riser(max(0, D1 - bar4), D1 - .06, .20)
k = 0
while D1 + k * bar4 < moon.KOMT - 1e-6:
    bar(D1 + k * bar4, k, moon.KOMT, oct=12 if k == 3 else 0); k += 1
riser(moon.KOMT, D2 - .1, .34)
add(low, bass(18 + 12, .9), moon.KOMT, .35)
k = 0
while D2 + k * bar4 < moon.DUUR:
    bar(D2 + k * bar4, k, moon.DUUR + 1, oct=0); k += 1
for a, g in ((D1, .30), (moon.GROOT["AUS"], .16), (moon.GROOT["CAN"], .16), (D2, .36), (moon.EINDE, .18)): add(fx, CRASH, a, g)

# korte galm op de koebellen, dan alles in stereo
ir = rng.standard_normal((2, int(SR * .5))) * np.exp(-np.arange(int(SR * .5)) / SR * 11); L = N + ir.shape[1]
wet = np.array([np.fft.irfft(np.fft.rfft(filt(bells, 500), L) * np.fft.rfft(q, L), L)[:N] for q in ir]); wet *= .16 * np.abs(bells).max() / np.abs(wet).max() * 1.6
mix = np.array([(low + bells) * duck + wet[c] * duck + drums + fx for c in (0, 1)])
mix = np.tanh(1.5 * mix); mix /= np.abs(mix).max() / .95
out = moon.ROOT / "public/music/moon-phonk.mp3"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-b:a", "192k", str(out)], input=mix.T.astype(np.float32).tobytes(), check=True)
print("geschreven:", out, round(N / SR, 1), "s")
