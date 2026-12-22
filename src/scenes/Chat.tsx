import { useMemo } from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame } from "remotion";
import { geoMercator, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import countries from "i18n-iso-countries";
import world from "world-atlas/countries-50m.json";
import { theme } from "../theme";
import { P, wordFrame, type SceneProps } from "./common";
import type { Seg } from "../Video";

/**
 * Format `chat`: landen als ballen met hun vlag ("countryballs") die met elkaar praten.
 * - ChatLayer (schermvullend, achter de tekst): een getekende lucht met heuvels en wolken, en de personages.
 *   Wie praat, beweegt zijn mond op de woorden, wipt mee op elk woord en leunt naar de ander; de ander kijkt hem aan.
 *   Ogen knipperen, wenkbrauwen tonen de stemming (`mood`: angry, smug, shocked, sad, happy).
 * - Scene `chat`: het cijfer of de clou (`big`) slaat bovenaan in op het woord `at`.
 * Alles is met code getekend (geen AI-beelden) en elke beweging loopt via springs, zodat niets hapert.
 */

type Cast = { id: string; flag: string; name: string };
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const castOf = (tl: any): Cast[] => (tl.cast ?? []).map((c: any) => ({ id: c.id, flag: c.flag ?? c.id, name: c.name ?? c.id }));

// Oogleden per stemming, in eenheden van de ooghoogte vanaf het midden: [boven binnen, boven buiten, onder binnen, onder buiten].
const LIDS: Record<string, [number, number, number, number]> = {
  neutral: [-1.3, -1.3, 1.3, 1.3],
  happy: [-1.3, -1.3, 0.25, 0.25],
  angry: [0.05, -0.95, 1.3, 1.3],
  smug: [-0.2, -0.3, 1.3, 1.3],
  shocked: [-1.3, -1.3, 1.3, 1.3],
  sad: [-0.95, 0.0, 1.3, 1.3],
};

const Backdrop: React.FC = () => {
  const f = useCurrentFrame();
  const cloud = (x0: number, y: number, s: number, speed: number, o: number) => {
    const x = ((x0 + f * speed) % 1500) - 250;
    return (
      <g transform={`translate(${x} ${y}) scale(${s})`} opacity={o}>
        <ellipse cx="0" cy="0" rx="90" ry="44" fill="#FFFFFF" />
        <ellipse cx="70" cy="-22" rx="70" ry="52" fill="#FFFFFF" />
        <ellipse cx="140" cy="4" rx="80" ry="40" fill="#FFFFFF" />
      </g>
    );
  };
  return (
    <AbsoluteFill>
      <svg width="1080" height="1920" viewBox="0 0 1080 1920">
        <defs>
          <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#2F7BEA" />
            <stop offset="0.55" stopColor="#7CC4FF" />
            <stop offset="0.8" stopColor="#FFE2B0" />
          </linearGradient>
          <radialGradient id="sun" cx="0.5" cy="0.5" r="0.5">
            <stop offset="0" stopColor="#FFF7D1" stopOpacity="1" />
            <stop offset="0.35" stopColor="#FFE07A" stopOpacity="0.9" />
            <stop offset="1" stopColor="#FFD050" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="hillA" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#7DD87A" /><stop offset="1" stopColor="#3E9E4B" /></linearGradient>
          <linearGradient id="hillB" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#58C060" /><stop offset="1" stopColor="#2C7A3A" /></linearGradient>
        </defs>
        <rect width="1080" height="1920" fill="url(#sky)" />
        <circle cx={820} cy={560 + 6 * Math.sin(f / 40)} r="260" fill="url(#sun)" />
        {cloud(80, 430, 1.1, 0.35, 0.95)}
        {cloud(700, 330, 0.8, 0.22, 0.85)}
        {cloud(1150, 560, 0.7, 0.28, 0.8)}
        <path d="M0 1010 C 220 900, 420 960, 600 920 C 800 880, 960 930, 1080 900 L1080 1920 L0 1920 Z" fill="url(#hillA)" />
        <path d="M0 1130 C 260 1060, 520 1120, 760 1080 C 900 1060, 1000 1080, 1080 1070 L1080 1920 L0 1920 Z" fill="url(#hillB)" />
        <rect y="1260" width="1080" height="660" fill="#24652F" />
      </svg>
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,0.28) 0%, rgba(0,0,0,0) 22%, rgba(0,0,0,0) 62%, rgba(0,0,0,0.55) 100%)" }} />
    </AbsoluteFill>
  );
};

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const GEO = feature(world as any, (world as any).objects.countries) as unknown as GeoJSON.FeatureCollection;
const PASTEL = ["#F3DCA6", "#E9C0A8", "#CFE0A4", "#C2D3EE", "#E6CBE3", "#F6E7B0", "#D9E8C8"];
const LEAD = ["#2FA05A", "#FF9F38", "#4C8BE0"];

/** Kaart van de streek van de personages (zoals in de grote countryball-kanalen): hun landen in eigen kleur, buren pastel. */
const MapBackdrop: React.FC<{ cast: Cast[] }> = ({ cast }) => {
  const f = useCurrentFrame();
  const shapes = useMemo(() => {
    const ids = cast.map((c) => String(countries.alpha2ToNumeric(c.flag.toUpperCase()) ?? ""));
    const mine = GEO.features.filter((g) => ids.includes(String(g.id).padStart(3, "0")));
    const proj = geoMercator().fitExtent([[90, 900], [990, 1780]], { type: "FeatureCollection", features: mine.length ? mine : GEO.features } as GeoJSON.FeatureCollection);
    const path = geoPath(proj);
    return GEO.features.filter((g) => g.id !== "010").map((g, i) => {
      const id = String(g.id).padStart(3, "0");
      const k = ids.indexOf(id);
      return { id, d: path(g) ?? "", fill: k >= 0 ? LEAD[k % LEAD.length] : PASTEL[(parseInt(id, 10) || i) % PASTEL.length], lead: k >= 0 };
    });
  }, [cast]);
  return (
    <AbsoluteFill style={{ background: "#7FC6EC" }}>
      <svg width="1080" height="1920" viewBox="0 0 1080 1920">
        {/* golfjes in de zee */}
        {[...Array(14)].map((_, k) => (
          <path key={k} d={`M ${(k * 157) % 1080} ${(k * 263) % 1920} q 18 -12 36 0 t 36 0`} stroke="#A9DBF4" strokeWidth="5" fill="none" opacity={0.7}
            transform={`translate(${12 * Math.sin((f + k * 9) / 20)} 0)`} />
        ))}
        {shapes.filter((x) => !x.lead).map((x) => <path key={x.id} d={x.d} fill={x.fill} stroke="#3A3A3A" strokeWidth="2.5" strokeLinejoin="round" />)}
        {shapes.filter((x) => x.lead).map((x) => <path key={x.id} d={x.d} fill={x.fill} stroke="#1A1A1A" strokeWidth="5" strokeLinejoin="round" />)}
      </svg>
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 50%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.35) 100%)" }} />
    </AbsoluteFill>
  );
};

export const Ball: React.FC<{
  c: Cast; x: number; y: number; d: number; face: number; talking: number; bump: number; lean: number;
  mood: string; moodP: number; prevMood: string; look: number; blink: boolean; shake: number; hop: number; dim: number; tag: number;
}> = ({ c, x, y, d, face, talking, bump, lean, mood, moodP, prevMood, look, blink, shake, hop, dim, tag }) => {
  // Klassieke countryball-ogen: wit, zonder pupil; de stemming zit in de oogleden (schuine snede bij boos, half dicht bij zelfvoldaan).
  const L = (m: string) => LIDS[m] ?? LIDS.neutral;
  const A = L(prevMood), B = L(mood);
  const lid = (k: 0 | 1 | 2 | 3) => A[k] + (B[k] - A[k]) * moodP;
  const shocked = mood === "shocked" ? moodP : prevMood === "shocked" ? 1 - moodP : 0;
  const r = d / 2;
  const eyeY = -r * 0.1, eyeDX = r * 0.3, eyeShift = face * r * 0.2 + look * r * 0.04;
  const eyeRx = r * 0.19 * (1 + 0.2 * shocked), eyeRy = r * 0.24 * (1 + 0.25 * shocked);
  const sw = d * 0.018;
  return (
    <div style={{
      position: "absolute", left: x - r, top: y - r - hop, width: d, height: d,
      transform: `translateX(${shake}px) rotate(${lean}deg) scale(${1 - bump * 0.5}, ${1 + bump})`, transformOrigin: "50% 100%",
      filter: dim ? `brightness(${1 - dim * 0.12})` : undefined,
    }}>
      {/* schaduw op de grond */}
      <div style={{ position: "absolute", left: d * 0.1, top: d * 0.93 + hop, width: d * 0.8, height: d * 0.12, borderRadius: "50%", background: "rgba(0,0,0,0.28)", filter: "blur(6px)", transform: `scale(${1 - hop / 400})` }} />
      <div style={{ position: "absolute", inset: 0, borderRadius: "50%", overflow: "hidden", border: `${d * 0.022}px solid #141414`, boxSizing: "border-box", boxShadow: "0 18px 40px rgba(0,0,0,0.35)" }}>
        <Img src={staticFile(`flags/${c.flag}.svg`)} style={{ position: "absolute", top: 0, left: -d * 0.17, height: "100%", width: d * 1.34, objectFit: "cover" }} />
        <div style={{ position: "absolute", inset: 0, background: "radial-gradient(circle at 32% 26%, rgba(255,255,255,0.45) 0%, rgba(255,255,255,0) 32%), radial-gradient(circle at 70% 80%, rgba(0,0,0,0.32) 0%, rgba(0,0,0,0) 55%)" }} />
      </div>
      <svg width={d} height={d} viewBox={`${-r} ${-r} ${d} ${d}`} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        {[-1, 1].map((side) => {
          const ex = side * eyeDX + eyeShift;
          const inX = ex - side * eyeRx * 1.3, outX = ex + side * eyeRx * 1.3;
          const topIn = eyeY + (blink ? 0.95 : lid(0)) * eyeRy, topOut = eyeY + (blink ? 0.95 : lid(1)) * eyeRy;
          const botIn = eyeY + lid(2) * eyeRy, botOut = eyeY + lid(3) * eyeRy;
          const id = `eye-${c.id}-${side}`;
          return (
            <g key={side}>
              <defs>
                <clipPath id={`${id}-lid`}><polygon points={`${inX},${topIn} ${outX},${topOut} ${outX},${botOut} ${inX},${botIn}`} /></clipPath>
                <clipPath id={`${id}-ell`}><ellipse cx={ex} cy={eyeY} rx={eyeRx + sw / 2} ry={eyeRy + sw / 2} /></clipPath>
              </defs>
              <g clipPath={`url(#${id}-lid)`}>
                <ellipse cx={ex} cy={eyeY} rx={eyeRx} ry={eyeRy} fill="#FFFFFF" stroke="#141414" strokeWidth={sw} />
              </g>
              <g clipPath={`url(#${id}-ell)`}>
                <line x1={inX} y1={topIn} x2={outX} y2={topOut} stroke="#141414" strokeWidth={sw * 1.3} strokeLinecap="round" />
                <line x1={inX} y1={botIn} x2={outX} y2={botOut} stroke="#141414" strokeWidth={sw * 1.3} strokeLinecap="round" />
              </g>
            </g>
          );
        })}
      </svg>
      <div style={{ position: "absolute", top: d + 6, left: -60, right: -60, display: "flex", justifyContent: "center", opacity: tag }}>
        <div style={{ background: "#FFFFFF", color: "#141414", fontWeight: 900, fontSize: 34, padding: "4px 20px", borderRadius: 16, textTransform: "uppercase", boxShadow: "0 8px 20px rgba(0,0,0,0.3)" }}>{c.name}</div>
      </div>
    </div>
  );
};

const rnd = (k: number) => { const x = Math.sin(k * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

/** Getekende dingen die rondvliegen bij een clou (`props.prop`). */
const PropIcon: React.FC<{ name: string; size: number }> = ({ name, size }) => {
  if (name === "football")
    return (
      <svg width={size} height={size} viewBox="-50 -50 100 100">
        <circle r="46" fill="#FFFFFF" stroke="#141414" strokeWidth="5" />
        <polygon points="0,-16 15,-5 9,13 -9,13 -15,-5" fill="#141414" />
        {[0, 72, 144, 216, 288].map((a) => <polygon key={a} transform={`rotate(${a}) translate(0 -38)`} points="0,-8 9,-1 6,8 -6,8 -9,-1" fill="#141414" />)}
      </svg>
    );
  if (name === "lunch")
    return (
      <svg width={size} height={size} viewBox="0 0 100 100">
        {[0, 1, 2].map((k) => <rect key={k} x="18" y={28 + k * 22} width="64" height="20" rx="6" fill="#C9D3DD" stroke="#141414" strokeWidth="4" />)}
        <path d="M30 28 V14 H70 V28" fill="none" stroke="#141414" strokeWidth="5" />
      </svg>
    );
  if (name === "stadium")
    return (
      <svg width={size} height={size} viewBox="0 0 100 100">
        <ellipse cx="50" cy="58" rx="46" ry="28" fill="#8C96A8" stroke="#141414" strokeWidth="4" />
        <ellipse cx="50" cy="56" rx="30" ry="15" fill="#4CB050" stroke="#141414" strokeWidth="3" />
        <rect x="47" y="48" width="6" height="14" fill="#E8D7A8" />
      </svg>
    );
  if (name === "trophy")
    return (
      <svg width={size} height={size} viewBox="0 0 100 100">
        <path d="M28 14 H72 V36 Q72 60 50 62 Q28 60 28 36 Z" fill="#FFC531" stroke="#141414" strokeWidth="4" />
        <path d="M28 22 H14 Q14 42 30 44 M72 22 H86 Q86 42 70 44" fill="none" stroke="#141414" strokeWidth="4" />
        <rect x="44" y="62" width="12" height="14" fill="#FFC531" stroke="#141414" strokeWidth="4" />
        <rect x="30" y="76" width="40" height="12" rx="3" fill="#7A4A21" stroke="#141414" strokeWidth="4" />
      </svg>
    );
  if (name === "cricket")
    return (
      <svg width={size} height={size} viewBox="0 0 100 100">
        <rect x="42" y="8" width="14" height="30" rx="4" fill="#7A4A21" stroke="#141414" strokeWidth="4" />
        <rect x="36" y="36" width="26" height="56" rx="10" fill="#E8C98A" stroke="#141414" strokeWidth="4" />
      </svg>
    );
  // geld (standaard)
  return (
    <svg width={size} height={size} viewBox="-50 -50 100 100">
      <circle r="44" fill="#FFC531" stroke="#141414" strokeWidth="5" />
      <circle r="32" fill="none" stroke="#C48A00" strokeWidth="4" />
      <text y="16" textAnchor="middle" fontSize="48" fontWeight="900" fill="#7A5200">$</text>
    </svg>
  );
};

/** Gevoel boven het hoofd: boze ader, uitroepteken, glimmers, zweetdruppel, hartjes. */
const Emote: React.FC<{ mood: string; age: number; x: number; y: number; side: number; f: number }> = ({ mood, age, x, y, side, f }) => {
  if (mood === "neutral" || age < 0) return null;
  const p = Math.min(1, age / 0.18);
  const pulse = 1 + 0.12 * Math.sin(f / 2.2);
  const common = { position: "absolute" as const, left: x + side * 70 - 60, top: y - 330, width: 120, height: 120, transform: `scale(${p * pulse})`, opacity: p };
  if (mood === "angry")
    return (
      <svg style={common} viewBox="-50 -50 100 100">
        {[0, 90, 180, 270].map((a) => <path key={a} transform={`rotate(${a})`} d="M8 -36 Q12 -14 34 -10" stroke="#E4252B" strokeWidth="10" fill="none" strokeLinecap="round" />)}
      </svg>
    );
  if (mood === "shocked")
    return (
      <svg style={{ ...common, transform: `translateY(${-14 * Math.abs(Math.sin(f / 3))}px) scale(${p})` }} viewBox="0 0 100 100">
        <rect x="40" y="6" width="20" height="56" rx="8" fill="#FFE14A" stroke="#141414" strokeWidth="5" />
        <circle cx="50" cy="82" r="11" fill="#FFE14A" stroke="#141414" strokeWidth="5" />
      </svg>
    );
  if (mood === "smug" || mood === "happy")
    return (
      <svg style={{ ...common, transform: `rotate(${f * 3}deg) scale(${p * pulse})` }} viewBox="-50 -50 100 100">
        {[[-20, -10, 1], [22, -22, 0.7], [10, 24, 0.55]].map(([sx, sy, k], i) => (
          <path key={i} transform={`translate(${sx} ${sy}) scale(${k})`} d="M0 -22 L6 -6 L22 0 L6 6 L0 22 L-6 6 L-22 0 L-6 -6 Z" fill={mood === "happy" ? "#FF5C8A" : "#FFE14A"} stroke="#141414" strokeWidth="3" />
        ))}
      </svg>
    );
  if (mood === "sad")
    return (
      <svg style={{ ...common, top: y - 250 + 40 * ((age * 1.2) % 1) }} viewBox="0 0 100 100">
        <path d="M50 8 Q78 52 66 70 Q50 88 34 70 Q22 52 50 8 Z" fill="#7CC8FF" stroke="#141414" strokeWidth="5" />
      </svg>
    );
  return null;
};

export const ChatLayer: React.FC<{ segments: Seg[]; fps: number; tl: unknown }> = ({ segments, fps, tl }) => {
  const f = useCurrentFrame();
  const t = f / fps;
  const cast = castOf(tl);
  const chat = segments.filter((s) => s.scene === "chat");
  if (!cast.length || !chat.length) return null;
  const n = cast.length;
  const d = n > 2 ? 350 : 440;
  const xs = n === 1 ? [540] : n === 2 ? [285, 795] : [200, 540, 880];
  const Y = 1210;
  const hitOf = (s: Seg) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const p: any = P(s);
    const w = p.at ? s.words.find((x) => x.word.toLowerCase().replace(/[^a-z0-9$]/g, "").startsWith(String(p.at).toLowerCase())) : undefined;
    return Math.min(w ? w.start : s.start, s.start + 0.9);
  };
  const cur = [...chat].reverse().find((s) => s.start <= t + 0.05) ?? chat[0];
  const idx = chat.indexOf(cur);
  const prev = idx > 0 ? chat[idx - 1] : undefined;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const pc: any = P(cur);
  const speaker = pc.who as string;
  const segF = Math.round(cur.start * fps);
  const moodP = spring({ frame: f - segF, fps, config: { damping: 14, stiffness: 160 } });
  const xOf = (id: string) => xs[Math.max(0, cast.findIndex((k) => k.id === id))];

  // Camera: zoomt in op wie praat, glijdt mee naar de volgende spreker, schokt bij elke clou.
  const zoomOf = (s: Seg | undefined, k: number) => (!s ? 1.0 : (P(s) as { twist?: boolean }).twist ? 1.3 : k % 2 ? 1.2 : 1.12);
  const camP = spring({ frame: f - segF, fps, config: { damping: 18, stiffness: 110, mass: 0.8 } });
  const fromZoom = prev ? zoomOf(prev, idx - 1) : 1.45; // opening: begint dicht op de eerste spreker en trekt terug
  const fromX = prev ? xOf(P(prev).who) : xOf(speaker);
  const zoom0 = fromZoom + (zoomOf(cur, idx) - fromZoom) * camP;
  const focus = fromX + (xOf(speaker) - fromX) * camP;
  const hf = Math.round(hitOf(cur) * fps);
  const since = f - hf;
  const big = pc.big || pc.prop;
  const amp = big && since >= 0 ? (pc.twist ? 26 : 15) * Math.exp(-since / 5) : 0;
  const zoom = zoom0 + (big && since >= 0 ? 0.06 * Math.exp(-since / 6) : 0);
  const shX = Math.sin(f * 1.9) * amp, shY = Math.cos(f * 2.3) * amp * 0.6;
  const pan = (540 - focus) * Math.min(1, (zoom - 1) * 2.2);
  const cam = `translate(${pan + shX}px, ${shY}px) scale(${zoom})`;
  const bgCam = `translate(${pan * 0.3 + shX * 0.4}px, ${shY * 0.4}px) scale(${1 + (zoom - 1) * 0.35})`;

  // Wending: snelheidslijnen achter de personages.
  const twistSeg = chat.find((s) => (P(s) as { twist?: boolean }).twist);
  const tw = twistSeg ? f - Math.round(hitOf(twistSeg) * fps) : -1;
  const lines = tw >= 0 && tw < 24 ? 1 - tw / 24 : 0;

  // Dingen die rondvliegen bij een clou met props.prop
  const rain = chat.filter((s) => (P(s) as { prop?: string }).prop).map((s) => ({ s, at: Math.round(hitOf(s) * fps) }));
  const enter = spring({ frame: f + 6, fps, config: { damping: 11, stiffness: 170, mass: 0.6 } });
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: bgCam, transformOrigin: "540px 1000px" }}>{(tl as { backdrop?: string }).backdrop === "sky" ? <Backdrop /> : <MapBackdrop cast={cast} />}</AbsoluteFill>
      {lines > 0 && (
        <svg width="1080" height="1920" style={{ position: "absolute", inset: 0, opacity: lines * 0.85 }}>
          {[...Array(28)].map((_, k) => {
            const a = (k / 28) * Math.PI * 2 + rnd(k) * 0.2;
            return <polygon key={k} fill="#FFFFFF" points={`${540 + Math.cos(a) * 300},${900 + Math.sin(a) * 300} ${540 + Math.cos(a - 0.03) * 1400},${900 + Math.sin(a - 0.03) * 1400} ${540 + Math.cos(a + 0.03) * 1400},${900 + Math.sin(a + 0.03) * 1400}`} />;
          })}
        </svg>
      )}
      <AbsoluteFill style={{ transform: cam, transformOrigin: `540px ${Y}px` }}>
        {cast.map((c, i) => {
          const talkingSeg = speaker === c.id;
          const w = talkingSeg ? cur.words.find((x) => t >= x.start - 0.02 && t <= x.end + 0.02) : undefined;
          const talking = w ? 0.45 + 0.55 * Math.abs(Math.sin((t - w.start) * 15)) : 0;
          const lastStart = talkingSeg ? [...cur.words].reverse().find((x) => x.start <= t)?.start : undefined;
          const bump = lastStart !== undefined && t < cur.end + 0.1 ? 0.07 * Math.exp(-(t - lastStart) * 9) : 0;
          const other = xs[(i + 1) % n] ?? 540;
          const face = n === 1 ? 0 : Math.sign(other - xs[i]);
          const mood = talkingSeg ? pc.mood ?? "neutral" : pc.react ?? "neutral";
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const pp: any = prev ? P(prev) : {};
          const prevMood = prev ? (pp.who === c.id ? pp.mood ?? "neutral" : pp.react ?? "neutral") : "neutral";
          const lean = talkingSeg ? face * 6 * moodP : -face * 2 * moodP;
          const look = talkingSeg ? face : Math.sign(xOf(speaker) - xs[i]) || face;
          const blink = (f + i * 37) % (100 + i * 23) < 4;
          const sinceSeg = (f - segF) / fps;
          const shake = mood === "angry" && sinceSeg < 0.7 ? Math.sin(f * 2.6) * 11 * (1 - sinceSeg / 0.7) : 0;
          const hop = (mood === "shocked" ? 90 : mood === "happy" ? 40 : 0) * Math.max(0, Math.sin(Math.min(1, sinceSeg / 0.42) * Math.PI));
          const idle = Math.sin((f + i * 20) / 14) * 8;
          // wie praat, stapt naar voren; de ander deinst een beetje terug
          const step = (talkingSeg ? 34 : -14) * face * moodP;
          const dropIn = interpolate(enter, [0, 1], [i === 0 ? -700 : 700, 0]);
          return (
            <div key={c.id}>
              <Ball c={c} x={xs[i] + step + dropIn} y={Y + idle} d={d * (talkingSeg ? 1.05 : 0.97)} face={face} talking={talking} bump={bump} lean={lean}
                mood={mood} moodP={moodP} prevMood={prevMood} look={look} blink={blink} shake={shake} hop={hop} dim={talkingSeg ? 0 : 1} tag={interpolate(t, [2.2, 2.6], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })} />
              <Emote mood={mood} age={sinceSeg - 0.1} x={xs[i] + step + dropIn} y={Y - hop} side={-face || 1} f={f} />
            </div>
          );
        })}
      </AbsoluteFill>
      {rain.map(({ s, at }, k) => {
        const age = (f - at) / fps;
        if (age < 0 || age > 1.6) return null;
        const p = P(s) as { prop: string; who: string };
        const x0 = xOf(p.who);
        return [...Array(12)].map((_, j) => {
          const vx = (rnd(k * 31 + j) - 0.5) * 1300, vy = -900 - rnd(k * 17 + j) * 900;
          const x = x0 + vx * age, y = 900 + vy * age + 1700 * age * age;
          return (
            <div key={`${k}-${j}`} style={{ position: "absolute", left: x - 45, top: y - 45, transform: `rotate(${(rnd(j) - 0.5) * 900 * age}deg) scale(${Math.min(1, age * 6)})`, opacity: age > 1.3 ? (1.6 - age) / 0.3 : 1 }}>
              <PropIcon name={p.prop} size={90} />
            </div>
          );
        });
      })}
      <Bubble seg={cur} t={t} f={f} fps={fps} x={(xOf(speaker) - 540) * zoom + 540 + pan} face={Math.sign(540 - xOf(speaker))} />
    </AbsoluteFill>
  );
};

/** Tekstballon boven wie praat; de woorden verschijnen terwijl ze uitgesproken worden. */
const Bubble: React.FC<{ seg: Seg; t: number; f: number; fps: number; x: number; face: number }> = ({ seg, t, f, fps, x, face }) => {
  const p = spring({ frame: f - Math.round(seg.start * fps), fps, config: { damping: 12, stiffness: 220, mass: 0.5 } });
  const shown = seg.words.filter((w) => w.start <= t + 0.04);
  const W = 700;
  const left = Math.max(40, Math.min(1080 - 40 - W, x - W / 2 + face * 60));
  const tailX = Math.max(left + 50, Math.min(left + W - 50, x));
  // `bubble` toont een kortere schrijfwijze dan wat gezegd wordt ("132,000" in plaats van "one hundred thirty-two thousand").
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const alt: string | undefined = (P(seg) as any).bubble;
  const words = alt ? alt.split(" ") : seg.words.map((w) => w.word);
  const cut = alt ? Math.ceil((shown.length / Math.max(1, seg.words.length)) * words.length) : shown.length;
  const size = words.join(" ").length > 48 ? 54 : 64;
  return (
    <div style={{ position: "absolute", left, bottom: 1920 - 880, width: W, transform: `scale(${interpolate(p, [0, 1], [0.6, 1])})`, transformOrigin: `${tailX - left}px 100%`, opacity: Math.min(1, p * 2) }}>
      <div style={{ position: "relative", background: "#FFFFFF", border: "6px solid #141414", borderRadius: 44, padding: "18px 28px", boxShadow: "0 14px 30px rgba(0,0,0,0.3)",
        fontSize: size, fontWeight: 900, lineHeight: 1.08, color: "#141414", textAlign: "center", textTransform: "uppercase", letterSpacing: -0.5 }}>
        {words.map((w, i) => (
          <span key={i} style={{ color: i === cut - 1 && t < seg.end ? "#E0281F" : "#141414" }}>{w}{i < words.length - 1 ? " " : ""}</span>
        ))}
        <svg width="70" height="60" style={{ position: "absolute", left: tailX - left - 35 - 6, bottom: -56 }} viewBox="0 0 70 60">
          <polygon points={face > 0 ? "6,0 60,0 10,56" : "10,0 64,0 60,56"} fill="#FFFFFF" stroke="#141414" strokeWidth="6" strokeLinejoin="round" />
          <rect x="0" y="0" width="70" height="7" fill="#FFFFFF" />
        </svg>
      </div>
    </div>
  );
};

const Big: React.FC<{ text: string; size: number }> = ({ text, size }) => (
  <div style={{ fontSize: size, fontWeight: 900, lineHeight: 1.02, letterSpacing: -1, textAlign: "center", color: theme.text, textTransform: "uppercase",
    WebkitTextStroke: `${size * 0.06}px #000`, paintOrder: "stroke fill", textShadow: "0 8px 30px rgba(0,0,0,0.6)" }}>
    {text.split(/(\*[^*]+\*)/).map((part, i) => part.startsWith("*") ? <span key={i} style={{ color: theme.pop }}>{part.slice(1, -1)}</span> : <span key={i}>{part}</span>)}
  </div>
);

/** Scene `chat`: de clou van de zin slaat bovenaan in (de personages zelf staan in ChatLayer). */
export const ChatScene: React.FC<SceneProps> = ({ segs, fps, offset }) => {
  const f = useCurrentFrame();
  const items = segs.map((s) => ({ ...P(s), start: Math.round((s.start - offset) * fps), at: Math.min(wordFrame(s, P(s).at, fps, offset), Math.round((s.start - offset) * fps) + Math.round(fps * 0.9)) }));
  // De laatste clou blijft staan tot er een nieuwe komt.
  const cur = [...items].reverse().find((x) => x.big && f >= x.at);
  if (!cur) return <div style={{ height: 1000 }} />;
  const p = spring({ frame: f - cur.at, fps, config: { damping: 11, stiffness: 190, mass: 0.6 } });
  const size = String(cur.big).length > 18 ? 84 : 104;
  return (
    <div style={{ height: 1000, width: 1000, display: "flex", flexDirection: "column", alignItems: "center", paddingTop: 0 }}>
      <div style={{ opacity: Math.min(1, p * 2), transform: `scale(${interpolate(p, [0, 1], [1.5, 1])}) rotate(${interpolate(p, [0, 1], [-3, 0])}deg)` }}>
        <Big text={cur.big} size={size} />
      </div>
    </div>
  );
};
