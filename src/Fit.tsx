import { useMemo } from "react";
import { AbsoluteFill, Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame } from "remotion";
import { geoAzimuthalEqualArea, geoCentroid, geoPath } from "d3-geo";
import timelineJson from "./timeline.json";
import { theme } from "./theme";
import { outline } from "./Headline";
import { features, mainland } from "./scenes/Maps";

/**
 * Format `fit`: "How many fit in India?" (docs/BRAIN.md, "De reeks").
 * De landen van de wereld vallen van klein naar groot in de vorm van één land. Elk vlak is exact op schaal: het aantal beeldpunten
 * is waarde / totaal van het grote land. Vraag, kaart en teller staan er vanaf beeld 1 en er valt altijd iets.
 */
type Row = [string, string, number];
type Piece = { code: string; label: string; x: number; y: number; w: number; h: number; cx: number; cy: number; px: number; at: number };
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const tl = timelineJson as any;
const fps: number = tl.fps;
const TOTAL: number = tl.durationInFrames;
const fit = tl.fit as { flag: string; label: string; tag: string; size: number; items: Row[]; next: Row; total: number; universe: number };
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const W = 1080, H = 1920;
const BOX = { x: 60, y: 640, w: 940, h: 850 };       // hier past het grote land in; onderaan en rechts blijven vrij voor de knoppen van de app
const FIRST = 0.12, LAST = 11.3, REJECT = 12.3, RESULT = 13.4; // seconden
const shadow = (w: number) => `${outline(w)}, 0 10px 26px rgba(0,0,0,0.5)`;

const build = () => {
  const shape = mainland(fit.flag, 0.012, 0.6);
  if (!shape) throw new Error(`Geen kaart voor ${fit.flag}`);
  const c = geoCentroid(shape);
  const proj = geoAzimuthalEqualArea().rotate([-c[0], -c[1]]).clipAngle(75);
  proj.fitExtent([[BOX.x, BOX.y], [BOX.x + BOX.w, BOX.y + BOX.h]], shape);
  const path = geoPath(proj);
  const d = path(shape) ?? "";
  const near = features.map((g) => path(g) ?? "").filter(Boolean);

  // Welke beeldpunten horen bij het land? Per rij tellen, zodat elk stuk precies de juiste oppervlakte krijgt.
  const cv = document.createElement("canvas");
  cv.width = W; cv.height = H;
  const ctx = cv.getContext("2d", { willReadFrequently: true })!;
  ctx.fill(new Path2D(d));
  const data = ctx.getImageData(0, 0, W, H).data;
  const on = (x: number, y: number) => data[(y * W + x) * 4 + 3] > 127;
  const rows = new Array(H).fill(0);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (on(x, y)) rows[y]++;
  const all = rows.reduce((a, b) => a + b, 0);
  const areas = fit.items.map(([, , v]) => (v / fit.size) * all);

  // Tempo: de kleine landen regenen, de grote komen een voor een.
  const n = areas.length;
  const weight = areas.map((_, i) => 0.035 + Math.exp(-(n - 1 - i) / 9));
  const sum = weight.reduce((a, b) => a + b, 0);
  let acc = 0;
  const at = weight.map((w) => { acc += w; return Math.round((FIRST + (LAST - FIRST) * (acc / sum)) * fps); });

  // Vullen van onder naar boven in lagen; per laag van links naar rechts.
  const pieces: Piece[] = [];
  let bottom = H;
  while (bottom > 0 && !rows[bottom - 1]) bottom--;
  let i = 0;
  while (i < n) {
    let k = i, need = 0, top = bottom, have = 0;
    while (k < n) {
      need += areas[k++];
      while (top > 0 && have < need) have += rows[--top];
      const h = bottom - top;
      if (need / (k - i) <= 1.5 * h * h && h >= 14) break;
    }
    const cols = new Array(W).fill(0);
    for (let y = top; y < bottom; y++) for (let x = 0; x < W; x++) if (on(x, y)) cols[x]++;
    const scale = have / need;            // de laag eindigt op een hele beeldlijn
    let x = cols.findIndex((v) => v > 0);
    let run = 0, goal = 0;
    for (; i < k; i++) {
      const x0 = x;
      goal += areas[i] * scale;
      let mx = 0, m = 0;
      while (x < W && run < goal - 0.5) { run += cols[x]; mx += x * cols[x]; m += cols[x]; x++; }
      const cx = m ? mx / m : x0;
      let my = 0, mm = 0;
      const xi = Math.min(W - 1, Math.round(cx));
      for (let y = top; y < bottom; y++) if (on(xi, y)) { my += y; mm++; }
      pieces.push({ code: fit.items[i][0], label: fit.items[i][1], x: x0, y: top, w: Math.max(1.5, x - x0), h: bottom - top, cx, cy: mm ? my / mm : (top + bottom) / 2, px: areas[i], at: at[i] });
    }
    bottom = top;
  }
  // Het gat dat bovenaan overblijft: daar probeert het volgende land het nog.
  let gx = 0, gy = 0, gm = 0;
  for (let y = 0; y < bottom; y++) for (let x = 0; x < W; x++) if (on(x, y)) { gx += x; gy += y; gm++; }
  const gap = gm ? { x: gx / gm, y: gy / gm } : { x: W / 2, y: bottom };
  return { d, near, pieces, gap, nextPx: (fit.next[2] / fit.size) * all };
};

const Flag: React.FC<{ code: string; style: React.CSSProperties }> = ({ code, style }) => (
  <Img src={staticFile(`flags/${code}.svg`)} style={{ position: "absolute", objectFit: "cover", ...style }} />
);

export const Fit: React.FC = () => {
  const f = useCurrentFrame();
  const { d, near, pieces, gap, nextPx } = useMemo(build, []);
  const map = useMemo(() => (
    <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
      <defs>
        <linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1767C4" /><stop offset="0.55" stopColor="#2F9BF0" /><stop offset="1" stopColor="#1A6FCB" /></linearGradient>
      </defs>
      <rect width={W} height={H} fill="url(#sea)" />
      <g transform="translate(0 9)" fill="#0F4E96" opacity={0.55}>{near.map((p, i) => <path key={i} d={p} />)}</g>
      <g fill="#79C267" stroke="#A9E08F" strokeWidth={2} strokeLinejoin="round">{near.map((p, i) => <path key={i} d={p} />)}</g>
      {/* Het grote land als een dikke plaat die boven de kaart uitsteekt */}
      {[26, 20, 14, 8].map((k) => <path key={k} d={d} transform={`translate(0 ${k})`} fill={k === 26 ? "rgba(4,20,50,0.55)" : "#B9A77A"} stroke={k === 26 ? "rgba(4,20,50,0.4)" : "#B9A77A"} strokeWidth={k === 26 ? 14 : 5} strokeLinejoin="round" />)}
      <path d={d} fill="#FFF6DD" />
    </svg>
  ), [d, near]);

  const landed = pieces.filter((p) => f >= p.at);
  const last = landed[landed.length - 1];
  const done = Math.round(RESULT * fps), reject = Math.round(REJECT * fps);
  const drain = interpolate(f, [TOTAL - 11, TOTAL - 1], [0, 1], { ...clamp, easing: (x) => x * x }); // alles valt eruit: het laatste beeld is weer het eerste
  const count = drain > 0 ? Math.round(landed.length * (1 - drain)) : landed.length;
  const filled = landed.reduce((a, p) => a + p.px, 0) / pieces.reduce((a, p) => a + p.px, 0) * (fit.total / fit.size) * (1 - drain);
  const big = spring({ frame: f - done, fps, config: { damping: 11, stiffness: 190, mass: 0.6 } }) * (1 - drain);

  // Camera: langzaam dichterbij, met een tik bij elke grote landing.
  const hit = [...pieces].reverse().find((p) => p.at <= f && p.px > 3500);
  const kick = (hit ? Math.exp(-(f - hit.at) / 3) * 0.018 : 0) + (f >= reject ? Math.exp(-(f - reject) / 4) * 0.045 : 0);
  const shake = f >= reject ? Math.exp(-(f - reject) / 6) * 16 * Math.sin((f - reject) * 2.3) : 0;
  const zoom = interpolate(f, [0, reject, TOTAL - 11, TOTAL - 1], [1, 1.05, 1.05, 1], clamp) + kick;

  // Naam van het laatste grote land, bij het stuk zelf.
  const named = last && last.px > 700 && f < reject - 8 ? last : null;
  const namePop = named ? spring({ frame: f - named.at, fps, config: { damping: 12, stiffness: 260, mass: 0.5 } }) : 0;

  // Het volgende land past niet: het valt op het gat, wordt rood en stuitert weg.
  const nh = Math.max(140, Math.sqrt(nextPx / 1.5)), nw = nh * 1.5; // nooit zo klein dat je hem mist
  const nx = Math.max(150, gap.x);
  const from = nx < W / 2 ? -1 : 1; // hij vliegt van opzij binnen, net als de andere landen hoog op de kaart
  const fall = interpolate(f, [reject - 30, reject], [0, 1], clamp);
  const away = interpolate(f, [reject + 26, reject + 44], [0, 1], { ...clamp, easing: (x) => x * x });
  const showNext = f >= reject - 30 && away < 1;

  return (
    <AbsoluteFill style={{ fontFamily: theme.font, background: "#2F9BF0", overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `translateX(${shake}px) scale(${zoom})`, transformOrigin: "50% 56%" }}>
        {map}
        <div style={{ position: "absolute", inset: 0, clipPath: `path('${d}')` }}>
          <div style={{ position: "absolute", inset: 0, transform: `translateY(${drain * 1300}px)` }}>
            {landed.map((p) => {
              const age = f - p.at;
              return (
                <div key={p.code} style={{ position: "absolute", left: p.x, top: p.y, width: p.w, height: p.h, overflow: "hidden", outline: p.px > 250 ? "2px solid rgba(255,255,255,0.9)" : undefined, outlineOffset: -1 }}>
                  <Flag code={p.code} style={{ inset: 0, width: "100%", height: "100%" }} />
                  {age < 9 && <div style={{ position: "absolute", inset: 0, background: "#FFF", opacity: 0.85 * (1 - age / 9) }} />}
                </div>
              );
            })}
          </div>
        </div>
        <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
          <path d={d} fill="none" stroke="#FFFFFF" strokeWidth={7} strokeLinejoin="round" />
        </svg>

        {/* Vlaggen die nog onderweg zijn */}
        {pieces.map((p, i) => {
          const dur = p.px > 700 ? Math.max(16, p.at - pieces[i - 1].at + 3) : 16; // het volgende land is al onderweg als het vorige landt
          if (f >= p.at || f < p.at - dur) return null;
          const t = (f - (p.at - dur)) / dur;
          const size = p.px > 700 ? Math.max(120, Math.min(330, Math.sqrt(p.px * 1.5))) : 84;
          const side = ((i * 137) % 100) / 100 - 0.5;
          // Hoog in het land is de val te kort om te zien (en zit de vlag achter de teller): dan vliegt hij van opzij binnen, over zee.
          const flyIn = p.px > 700 && p.cy < 1080;
          const dir = p.cx < W / 2 - 40 ? -1 : p.cx > W / 2 + 40 ? 1 : i % 2 ? 1 : -1;
          const x = flyIn ? p.cx + dir * (dir < 0 ? p.cx + 120 : W - p.cx + 120) * (1 - t) : p.cx + side * 520 * (1 - t);
          const y = flyIn ? p.cy + 230 * (1 - t) - 150 * Math.sin(Math.PI * t) : interpolate(t * t, [0, 1], [560, p.cy]);
          return <Flag key={p.code} code={p.code} style={{ left: x - size / 2, top: y - size / 3, width: size, height: size / 1.5, borderRadius: 8, border: "3px solid #FFF", boxShadow: "0 16px 26px rgba(0,0,0,0.4)", transform: `rotate(${side * 70 * (1 - t)}deg) scale(${t > 0.75 && p.px <= 700 ? 1 - (t - 0.75) * 2.8 : 1})` }} />;
        })}

        {named && (
          <div style={{ position: "absolute", left: Math.min(850, Math.max(210, named.cx)), top: Math.max(690, named.y - 14), transform: `translate(-50%, -100%) scale(${0.6 + 0.4 * namePop})`, padding: "6px 22px 9px", borderRadius: 18, background: "#0A1430", border: "4px solid #FFF", color: "#FFF", fontSize: 50, fontWeight: 900, whiteSpace: "nowrap" }}>{named.label}</div>
        )}

        {showNext && (
          <div style={{ position: "absolute", left: nx + from * (from < 0 ? nx + 160 : W - nx + 160) * (1 - fall) + away * 760, top: gap.y + 230 * (1 - fall) - 150 * Math.sin(Math.PI * fall) + (f > reject ? -Math.abs(Math.sin((f - reject) / 5)) * 60 * Math.exp(-(f - reject) / 22) : 0) - 500 * away * (1 - away), transform: `translate(-50%, -50%) rotate(${away * 80 + (f > reject ? 5 * Math.sin((f - reject) * 0.9) : 0)}deg)`, width: nw, height: nh }}>
            <Flag code={fit.next[0]} style={{ inset: 0, width: "100%", height: "100%", borderRadius: 8, border: `6px solid ${f >= reject ? "#FF2D46" : "#FFF"}`, boxSizing: "border-box", boxShadow: "0 22px 40px rgba(0,0,0,0.5)" }} />
          </div>
        )}
        {f >= reject && f < done + 2 && (
          <div style={{ position: "absolute", left: W / 2, top: Math.min(1330, gap.y + nh / 2 + 34), transform: `translateX(-50%) scale(${spring({ frame: f - reject, fps, config: { damping: 10, stiffness: 240, mass: 0.5 } })}) rotate(-3deg)`, padding: "8px 30px 14px", borderRadius: 22, background: "#FF2D46", border: "6px solid #FFF", color: "#FFF", fontSize: Math.min(76, 1300 / (fit.next[1].length + 9)), fontWeight: 900, textTransform: "uppercase", whiteSpace: "nowrap", boxShadow: "0 18px 40px rgba(0,0,0,0.45)" }}>{fit.next[1]}: too big!</div>
        )}
      </AbsoluteFill>

      {/* Vraag en teller: vanaf het eerste beeld, de hele video */}
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(3,14,44,0.82) 0%, rgba(3,14,44,0.62) 24%, transparent 36%, transparent 80%, rgba(3,14,44,0.5) 100%)" }} />
      <div style={{ position: "absolute", top: 116, width: "100%", textAlign: "center" }}>
        <span style={{ display: "inline-block", padding: "6px 28px 10px", borderRadius: 40, background: "#FFF", color: "#0A0F1E", fontSize: 48, fontWeight: 900 }}>{fit.tag}</span>
        <div style={{ marginTop: 12, color: "#FFF", fontSize: 68, fontWeight: 900, letterSpacing: -2, lineHeight: 1, textShadow: shadow(5) }}>{fit.flag === "ph" ? "HOW MANY FIT IN THE" : "HOW MANY COUNTRIES FIT IN"}</div>
        <div style={{ marginTop: 10, display: "flex", justifyContent: "center", alignItems: "center", gap: 26 }}>
          <Img src={staticFile(`flags/${fit.flag}.svg`)} style={{ height: Math.min(104, 820 / fit.label.length), borderRadius: 12, border: "4px solid #FFF" }} />
          <span style={{ color: theme.pop, fontSize: Math.min(140, 1130 / fit.label.length), fontWeight: 900, letterSpacing: -4, lineHeight: 1, textTransform: "uppercase", textShadow: shadow(9) }}>{fit.label}?</span>
        </div>
      </div>
      <div style={{ position: "absolute", top: 462, left: 90, width: 900, height: 92, borderRadius: 26, background: "rgba(3,14,44,0.75)", border: "4px solid #FFF", overflow: "hidden", opacity: 1 - big }}>
        <div style={{ position: "absolute", inset: 0, width: `${filled * 100}%`, background: filled > 0.85 ? "#FF7A1A" : theme.accent }} />
        <div style={{ position: "absolute", inset: 0, display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0 28px", color: "#FFF", fontWeight: 900, fontSize: 56, fontVariantNumeric: "tabular-nums", textShadow: shadow(4) }}>
          <span>{count} <span style={{ fontSize: 40 }}>IN</span></span><span>{(filled * 100).toFixed(filled > 0.1 ? 0 : 1)}% <span style={{ fontSize: 40 }}>FULL</span></span>
        </div>
      </div>

      {big > 0.01 && (
        <div style={{ position: "absolute", top: 760, width: "100%", textAlign: "center", transform: `scale(${big * (1 + 0.035 * Math.sin((f - done) / 2.2))}) rotate(${-3 + 2 * Math.sin((f - done) / 3.5)}deg)`, color: theme.pop, fontWeight: 900, textShadow: shadow(14) }}>
          <div style={{ fontSize: 400, letterSpacing: -18, lineHeight: 0.9 }}>{pieces.length}</div>
          <div style={{ fontSize: 112, letterSpacing: -3, color: "#FFF" }}>COUNTRIES</div>
        </div>
      )}
      <div style={{ position: "absolute", bottom: 40, width: "100%", textAlign: "center", color: "rgba(255,255,255,0.9)", fontSize: 24, fontWeight: 700, textShadow: "0 2px 6px #000" }}>
        Money, Mapped · {fit.universe} UN countries with data, smallest first · World Bank {tl.fit.year}
      </div>

      <Audio src={staticFile("voice.wav")} />
      <Audio src={staticFile(`music/${tl.music}.mp3`)} volume={(fr) => (tl.voiceless ? 0.95 : 0.2) * Math.min(1, (fr + 3) / 6)} />
      <Sequence durationInFrames={60}><Audio src={staticFile("sfx/whoosh.wav")} volume={0.5} /></Sequence>
      {pieces.filter((p, i) => i === 0 || p.at - pieces[i - 1].at >= 4 || i % 6 === 0).map((p) => (
        <Sequence key={p.code} from={p.at} durationInFrames={30}><Audio src={staticFile(p.px > 14000 ? "sfx/boom.wav" : "sfx/pop.wav")} volume={p.px > 14000 ? 0.55 : p.px > 700 ? 0.5 : 0.22} /></Sequence>
      ))}
      <Sequence from={reject - 32} durationInFrames={45}><Audio src={staticFile("sfx/rise.wav")} volume={0.6} /></Sequence>
      <Sequence from={reject} durationInFrames={60}><Audio src={staticFile("sfx/boom.wav")} volume={0.95} /></Sequence>
      <Sequence from={done} durationInFrames={50}><Audio src={staticFile("sfx/ding.wav")} volume={0.7} /></Sequence>
      <Sequence from={TOTAL - 13}><Audio src={staticFile("sfx/whoosh.wav")} volume={0.55} /></Sequence>
    </AbsoluteFill>
  );
};
