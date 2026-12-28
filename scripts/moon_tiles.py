"""Verdeelt de maan in vakken op ware grootte (numpy). Schrijft public/plate/moon/tegels.json en de vlaggen als png."""
import json, math, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import moon

OUT = moon.ROOT / "public/plate/moon"


def sphere(n):
    i = np.arange(n) + .5
    z, a = 1 - 2 * i / n, math.pi * (1 + 5 ** .5) * i
    r = np.sqrt(1 - z * z)
    return np.c_[r * np.cos(a), r * np.sin(a), z]


def vec(lon, lat):
    lon, lat = np.radians(lon), np.radians(lat)
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1)


def solve(x, n=160000, rounds=500):
    """Vermogensdiagram op de bol: elk vak krijgt precies zijn deel. Het laatste vak is het gat dat overblijft."""
    rows, rng = x["landen"], np.random.default_rng(7)
    want = np.array([max(r["area"], moon.MINI) for r in rows] + [0])
    want[-1] = moon.MOON - want.sum()
    frac = want / moon.MOON
    # de drie reuzen en het gat krijgen een vaste plek; de rest komt ertussen, op de lengte die dan naar de kijker kijkt
    vast = {**{k: vec(*v) for k, v in {"USA": (55, 6), "AUS": (164, -6), "CAN": (270, 6)}.items()}, "GAT": vec(333, 2)}
    names = [r["iso3"] for r in rows] + ["GAT"]
    rad = np.arccos(1 - 2 * frac)
    free = sphere(6000)
    for k, v in vast.items():
        free = free[np.arccos(np.clip(free @ v, -1, 1)) > rad[names.index(k)] * 1.0]
    P, done = np.zeros((len(names), 3)), []
    for k, v in vast.items():
        P[names.index(k)] = v
    for i in sorted(range(len(rows)), key=lambda i: (i > 7, -frac[i])):  # de eerste acht kiezen eerst: die moet je zien
        if names[i] in vast:
            continue
        o = np.interp(rows[i]["t"], [0, 2.6, 4.2, 6.5, 8.4, 12.8], [0, 12, 108, 218, 318, 350])
        d = np.abs((np.degrees(np.arctan2(free[:, 1], free[:, 0])) - o + 180) % 360 - 180) / 40 + np.abs(free[:, 2]) * .9 + (free[:, 2] < 0) * .8
        for j in done:
            d += 5 * np.clip(1 - np.arccos(np.clip(free @ P[j], -1, 1)) / ((rad[i] + rad[j]) * .95), 0, 1)
        P[i] = free[d.argmin()]
        done.append(i)
    S, w = sphere(n), rad ** 2
    big = np.array([m in vast for m in names])
    for k in range(rounds):
        own = (2 * S @ P.T + w).argmax(1)
        have = np.bincount(own, minlength=len(P)) / n
        D = np.linalg.norm(P[:, None] - P[None], axis=2) + 9 * np.eye(len(P))
        w += np.clip((frac - have) / np.sqrt(frac), -.3, .3) * np.clip(D.min(1), .02, .6) * (.8 if k < rounds * .6 else .35)
        if k < rounds * .55 and k % 4 == 0:
            for j in np.flatnonzero(~big & (have > 0)):
                c = S[own == j].mean(0)
                P[j] += .4 * (c / np.linalg.norm(c) - P[j])
                P[j] /= np.linalg.norm(P[j])
    own = (2 * S @ P.T + w).argmax(1)
    have = np.bincount(own, minlength=len(P)) / n
    C = np.array([S[own == j].mean(0) if (own == j).any() else P[j] for j in range(len(P))])
    C /= np.linalg.norm(C, axis=1)[:, None]
    R = [float(np.arccos(np.clip(S[own == j] @ C[j], -1, 1)).max()) if (own == j).any() else 0 for j in range(len(P))]
    err = np.abs(have - frac) / frac
    print("te klein/groot:", [(names[j], round(have[j] / frac[j], 2)) for j in np.argsort(-err)[:6]])
    print("grootste afwijking %.1f%%, leeg %d" % (err.max() * 100, (have == 0).sum()), "gat", round(have[-1] * 100, 2), "%")
    return P, w, C, R


def craters(W=4096, H=2048, n=5200):
    """Eigen maanoppervlak: hoogte (kraters en ruis) en kleur (donkere vlaktes), als grijze png's."""
    from PIL import Image, ImageFilter
    rng = np.random.default_rng(11)
    lon, lat = np.linspace(0, 360, W, endpoint=False), np.linspace(90, -90, H)
    h, ray = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)

    def noise(size, seed):  # vloeiende ruis op de bol zelf, dus zonder naad of uitgerekte polen
        r2, out = np.random.default_rng(seed), 0
        g = vec(*np.meshgrid(lon[::4], lat[::4]))
        for _ in range(28):
            d = r2.normal(size=3); out = out + np.sin(g @ d * size + r2.uniform(0, 6.28))
        a = np.asarray(Image.fromarray((out / 5.3).astype(np.float32)).resize((W, H), Image.BICUBIC))
        return a
    c = sphere(200000)[rng.choice(200000, n, replace=False)]
    size = np.clip(.0045 * (1 - rng.random(n)) ** (-1 / 1.75), 0, .16)
    for v, r in sorted(zip(map(tuple, c), size), key=lambda q: -q[1]):
        v, reach = np.array(v), r * 1.7
        la, lo = math.degrees(math.asin(v[2])), math.degrees(math.atan2(v[1], v[0])) % 360
        y0, y1 = int((90 - la - math.degrees(reach)) / 180 * H), int((90 - la + math.degrees(reach)) / 180 * H) + 2
        y = np.arange(max(0, y0), min(H, y1))
        dl = min(180, math.degrees(reach) / max(.03, math.cos(math.radians(min(89, abs(la) + math.degrees(reach))))))
        xs = np.arange(int((lo - dl) / 360 * W), int((lo + dl) / 360 * W) + 1)[:W] % W
        d = np.arccos(np.clip(vec(*np.meshgrid(lon[xs], lat[y])) @ v, -1, 1)) / r
        bowl = np.where(d < 1, d ** 2 * 1.35 - 1, .35 * np.exp(-((d - 1) / .22) ** 2)) * r
        h[np.ix_(y, xs)] = h[np.ix_(y, xs)] * np.clip(d - .1, .25, 1) + bowl
        if rng.random() < .10:
            ray[np.ix_(y, xs)] += np.exp(-d ** 2 * 1.2) * .35
    big, fine = noise(2.6, 3) + .35 * noise(7, 4), noise(40, 5)
    sea = 1 / (1 + np.exp(-(big - .55) * 5))
    hh = h * (1 - .55 * sea) + fine * .0009 + rng.normal(0, .0006, h.shape)
    col = .60 - .27 * sea + .035 * fine + .8 * h + ray * .45 + rng.normal(0, .012, h.shape)
    hh = (hh - hh.min()) / (hh.max() - hh.min())
    Image.fromarray((hh * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6)).save(OUT / "hoogte.png")
    Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)).save(OUT / "kleur.png")


if __name__ == "__main__":
    import resvg_py
    x = moon.expand()
    (OUT / "vlag").mkdir(parents=True, exist_ok=True)
    craters()
    P, w, C, R = solve(x)
    for c in [r["c"] for r in x["landen"]] + x["rest"]:
        svg = (moon.ROOT / f"public/flags/{c}.svg").read_text()
        (OUT / f"vlag/{c}.png").write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=1200 if c not in x['rest'][1:] else 200)))
    json.dump({"P": P.tolist(), "w": w.tolist(), "C": C.tolist(), "R": R, "x": x}, open(OUT / "tegels.json", "w"))
    ll = lambda v: (round(math.degrees(math.atan2(v[1], v[0])) % 360), round(math.degrees(math.asin(v[2]))))
    print([(r["iso3"], ll(c)) for r, c in zip(x["landen"], C)], "gat", ll(C[-1]), round(math.degrees(R[-1])))
