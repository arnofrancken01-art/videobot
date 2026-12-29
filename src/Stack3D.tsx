import { AbsoluteFill, Audio, Img, Sequence, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame } from "remotion";
import { useEffect, useState } from "react";
import timelineJson from "./timeline.json";
import { theme } from "./theme";
import { Captions } from "./Captions";
import { outline } from "./Headline";
import type { Seg } from "./Video";

/**
 * Format `stack3d`: 3D-beeld uit Blender (scripts/blender_stack.py) met scherpe tekst erbovenop.
 * Blender geeft per frame door waar elk blok op het scherm staat, zodat labels en teller aan de blokken vastzitten.
 */
type Pt = [number, number];
type Layout = {
  drops: { flag: string; label: string; value: number; t: number }[];
  reveal: number;
  frames: { hero: Pt; blocks: ([Pt, Pt] | null)[] }[];
};
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const tl = timelineJson as any;
const fps: number = tl.fps;
const END: number = tl.durationInFrames / fps;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
// Tijdens het stapelen staat de naam al op het blok; dan geen ondertitel eronder.
const spoken = (tl.segments as Seg[]).filter((s) => ((s.props as { drops?: unknown[] }).drops?.length ?? 0) < 2);
// Bevolking in miljoenen ("1,464M"), oppervlakte in miljoen km² ("9.15M km²").
const area = String(tl.indicator).startsWith("AG.LND");
const mln = (v: number) => (area ? `${v.toFixed(2)}M km²` : `${Math.round(v).toLocaleString("en-US")}M`);
const shadow = (w: number) => `${outline(w)}, 0 10px 26px rgba(0,0,0,0.55)`;

const Tag: React.FC<{ x: number; y: number; flag?: string; name: string; value: string; color: string; up?: boolean }> = ({ x, y, flag, name, value, color, up }) => (
  <div style={{ position: "absolute", left: x, top: y, transform: "translate(-50%, -100%)", textAlign: "center", whiteSpace: "nowrap" }}>
    <div style={{ display: "inline-flex", alignItems: "center", gap: 14, padding: "10px 24px 12px", borderRadius: 24, background: color, boxShadow: "0 14px 34px rgba(0,0,0,0.4)", color: "#0A0F1E", fontWeight: 900 }}>
      {flag && <Img src={staticFile(`flags/${flag}.svg`)} style={{ height: 44, borderRadius: 7 }} />}
      <span style={{ fontSize: 40 }}>{name}</span>
      <span style={{ fontSize: area ? 46 : 58, letterSpacing: -2, fontVariantNumeric: "tabular-nums" }}>{value}</span>
      {up && <span style={{ fontSize: 40 }}>▲</span>}
    </div>
  </div>
);

/** Confetti als de stapel wint. Rekent alles uit het framenummer, dus elke render is gelijk. */
const Confetti: React.FC<{ x: number; y: number; t: number }> = ({ x, y, t }) => (
  <>
    {Array.from({ length: 70 }, (_, i) => {
      const r = (k: number) => { const v = Math.sin((i + 1) * k) * 43758.5; return v - Math.floor(v); };
      const angle = -Math.PI / 2 + (r(12.9) - 0.5) * 2.4;
      const speed = 700 + 900 * r(78.2);
      return (
        <div key={i} style={{ position: "absolute", left: x + Math.cos(angle) * speed * t, top: y + Math.sin(angle) * speed * t + 1100 * t * t, width: 16 + 14 * r(3.7), height: 12 + 10 * r(5.1), borderRadius: 3, background: [theme.pop, "#FFFFFF", "#FF5A5F", "#3DDC97", "#4DA3FF"][i % 5], transform: `rotate(${r(9.3) * 360 + t * 500 * (r(2.2) - 0.5)}deg) scaleY(${Math.cos(t * 9 + i)})`, opacity: interpolate(t, [0, 0.03, 1.3, 1.7], [0, 1, 1, 0], clamp) }} />
      );
    })}
  </>
);

export const Stack3D: React.FC = () => {
  const f = useCurrentFrame();
  const t = f / fps;
  const [layout, setLayout] = useState<Layout | null>(null);
  const [handle] = useState(() => delayRender("layout"));
  useEffect(() => {
    fetch(staticFile("plate/layout.json")).then((r) => r.json()).then((l) => { setLayout(l); continueRender(handle); });
  }, [handle]);
  if (!layout) return null;

  const row = layout.frames[Math.min(f, layout.frames.length - 1)];
  const landed = layout.drops.filter((d) => t >= d.t);
  const last = landed.length - 1;
  const total = landed.reduce((n, d) => n + d.value, 0);
  const count = last < 0 ? 0 : total - layout.drops[last].value * (1 - interpolate(t - layout.drops[last].t, [0, 0.35], [0, 1], clamp));
  const ending = t > END - 0.6;
  const active = last >= 0 && !ending;
  const now = [...(tl.segments as Seg[])].reverse().find((s) => t >= s.start - 0.05);
  const talking = !!now && spoken.includes(now);
  const [hx, hy] = row.hero;
  const heroOff = hy < 440;
  const topPt = active ? row.blocks[last]![1] : null;
  const gap = tl.hero.value - layout.drops.reduce((n, d) => n + d.value, 0);
  const win = gap < 0; // "net wel": de stapel komt boven de toren uit
  const diff = area ? `${(Math.round(Math.abs(gap) * 100) * 10000).toLocaleString("en-US")} km²` : mln(Math.abs(gap));
  const close = !!topPt && Math.abs(topPt[1] - hy) < 150; // tags naast elkaar: namen weg, anders overlappen ze
  const gapIn = spring({ frame: f - Math.round((layout.reveal + 1.55) * fps), fps, config: { damping: 11, stiffness: 190 } });
  const apart = topPt ? Math.max(0, 400 - (topPt[0] - hx)) / 2 : 0; // in het totaalbeeld staan de torens dicht bij elkaar
  const t1 = layout.drops[0].t;
  const big = interpolate(t, [t1 - 0.8, t1 - 0.45], [1, 0], clamp) + interpolate(t, [END - 0.35, END - 0.1], [0, 1], clamp);

  return (
    <AbsoluteFill style={{ fontFamily: theme.font, background: "#5AA9F0" }}>
      <Img src={staticFile(`plate/${String(f).padStart(5, "0")}.jpg`)} style={{ width: 1080, height: 1920 }} />
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(3,12,40,0.45) 0%, transparent 20%, transparent 66%, rgba(3,12,40,0.45) 100%)" }} />

      {/* Naam en aantal op elk blok, zolang het blok hoog genoeg in beeld is */}
      {active && layout.drops.map((d, i) => {
        const b = row.blocks[i];
        if (!b || t < d.t) return null;
        const h = b[0][1] - b[1][1];
        const fresh = i === last && t - d.t < 0.9 && t < layout.reveal;
        const pop = spring({ frame: f - Math.round(d.t * fps), fps, config: { damping: 10, stiffness: 260, mass: 0.5 } });
        const size = fresh ? 92 : Math.min(54, h * 0.62);
        const mid = (b[0][1] + b[1][1]) / 2;
        const under = talking && mid > 1215 && mid < 1480; // hier staat de ondertitel
        const climax = fresh && i === layout.drops.length - 1 && b[1][1] < 1140;
        const y = under && climax ? 1200 : mid;
        if (size < 22 || y < 330 || y > 1560 || (under && !climax)) return null; // niet door de ondertitel heen
        return (
          <div key={d.flag} style={{ position: "absolute", left: b[0][0], top: y, transform: `translate(-50%, -50%) scale(${fresh ? 1.5 - 0.5 * pop : 1})`, color: "#FFF", fontSize: size, fontWeight: 900, letterSpacing: -1.5, whiteSpace: "nowrap", textShadow: shadow(size / 13), zIndex: fresh ? 3 : 1 }}>
            {d.label.toUpperCase()}
          </div>
        );
      })}

      {/* Net wel: de lijn loopt van de stapel over de toren, het verschil staat boven de toren */}
      {win && active && topPt && gapIn > 0.01 && (
        <>
          <div style={{ position: "absolute", right: 1080 - topPt[0], top: topPt[1] - 3, width: (topPt[0] - hx + 260) * gapIn, height: 7, background: theme.pop, boxShadow: "0 0 18px rgba(0,0,0,0.6)" }} />
          <div style={{ position: "absolute", left: area ? 540 : Math.max(315, hx), top: topPt[1] - (area ? 125 : 34), transform: `translate(-50%, -100%) scale(${gapIn})`, color: theme.pop, fontSize: 88, fontWeight: 900, letterSpacing: -3, whiteSpace: "nowrap", textShadow: shadow(8) }}>{diff} MORE</div>
          <Confetti x={topPt[0]} y={topPt[1]} t={t - layout.reveal - 1.55} />
        </>
      )}

      {/* Net niet, het gaatje: zoveel mensen komt de stapel tekort */}
      {!win && active && topPt && gapIn > 0.01 && (
        <>
          <div style={{ position: "absolute", left: hx, top: hy - 3, width: (topPt[0] - hx + 260) * gapIn, height: 7, background: theme.pop, boxShadow: "0 0 18px rgba(0,0,0,0.6)" }} />
          <div style={{ position: "absolute", left: area ? 540 : topPt[0], top: hy - (area ? 125 : 34), transform: `translate(-50%, -100%) scale(${gapIn})`, color: theme.pop, fontSize: 88, fontWeight: 900, letterSpacing: -3, whiteSpace: "nowrap", textShadow: shadow(8) }}>{diff} SHORT</div>
        </>
      )}

      {t > t1 - 0.4 && !ending && !(win && gapIn > 0.01) && <Tag x={Math.max((area ? 250 : 215) + 12 * tl.hero.label.length, Math.min(420, hx) - apart)} y={heroOff ? 420 : hy - (gapIn > 0.01 ? 34 : 22)} flag={tl.hero.flag} name={close ? "" : tl.hero.label.toUpperCase()} value={mln(tl.hero.value)} color="#FFFFFF" up={heroOff} />}
      {active && topPt && (win || gapIn <= 0.01) && <Tag x={topPt[0] + apart} y={Math.max(420, topPt[1] - 44)} name={close ? "" : `${landed.length} ${landed.length === 1 ? "COUNTRY" : "COUNTRIES"}`} value={mln(count)} color={theme.pop} />}

      {/* Kop: vult het openingsbeeld en blijft daarna klein bovenaan staan */}
      <div style={{ position: "absolute", top: interpolate(big, [0, 1], [150, 170]), width: "100%", textAlign: "center", color: "#FFF", fontWeight: 900, letterSpacing: -4, lineHeight: 0.98, fontSize: interpolate(big, [0, 1], [70, 142]), textShadow: shadow(interpolate(big, [0, 1], [6, 11])), textTransform: "uppercase", whiteSpace: "pre-line" }}>
        {(big > 0.02 ? (tl.headline as string).replace(" vs ", "\nvs ") : (tl.headline as string)).split(/(\*[^*]+\*)/).filter(Boolean).map((p, i) => p.startsWith("*") ? <span key={i} style={{ color: theme.pop }}>{p.slice(1, -1)}</span> : <span key={i}>{p}</span>)}
      </div>

      {/* Waarover gaat de vergelijking? Alleen in het openingsbeeld */}
      <div style={{ position: "absolute", top: 92, width: "100%", textAlign: "center", opacity: big }}>
        <span style={{ display: "inline-block", padding: "8px 26px 10px", borderRadius: 40, background: theme.pop, color: "#0A0F1E", fontSize: 44, fontWeight: 900 }}>{area ? "BY LAND SIZE" : "BY POPULATION"}</span>
      </div>

      {talking && <Captions segments={spoken} fps={fps} hold={1.5} />}{/* hold: anders flitst de vraag terug na de landnamen */}
      <div style={{ position: "absolute", bottom: 40, width: "100%", textAlign: "center", color: "rgba(255,255,255,0.85)", fontSize: 24, fontWeight: 700, textShadow: "0 2px 6px #000" }}>
        Money, Mapped · Heights to scale · Source: {String(tl.source).split(",")[0]}
      </div>

      <Audio src={staticFile("voice.wav")} />
      <Audio src={staticFile(`music/${tl.music}.mp3`)} volume={(fr) => 0.2 * Math.min(1, (fr + 3) / 6)} />
      <Sequence durationInFrames={60}><Audio src={staticFile("sfx/boom.wav")} volume={0.5} /></Sequence>
      <Sequence from={Math.max(0, Math.round((t1 - 0.85) * fps))} durationInFrames={60}><Audio src={staticFile("sfx/whoosh.wav")} volume={0.55} /></Sequence>
      {layout.drops.map((d, i) => (
        <Sequence key={d.flag} from={Math.round(d.t * fps)} durationInFrames={60}>
          <Audio src={staticFile(d.value > tl.hero.value * 0.07 ? "sfx/boom.wav" : "sfx/pop.wav")} volume={d.value > tl.hero.value * 0.2 ? 1 : 0.45 + i * 0.04} />
        </Sequence>
      ))}
      <Sequence from={Math.max(0, Math.round((layout.drops[layout.drops.length - 1].t - 1) * fps))} durationInFrames={60}><Audio src={staticFile("sfx/rise.wav")} volume={0.6} /></Sequence>
      <Sequence from={Math.round((layout.reveal + 1.55) * fps)} durationInFrames={60}><Audio src={staticFile("sfx/ding.wav")} volume={0.7} /></Sequence>
      <Sequence from={Math.round((END - 0.6) * fps)}><Audio src={staticFile("sfx/whoosh.wav")} volume={0.55} /></Sequence>
    </AbsoluteFill>
  );
};
