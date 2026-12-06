import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame } from "remotion";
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

const BROWS: Record<string, { tilt: number; lift: number; show: number }> = {
  neutral: { tilt: 0, lift: 0, show: 0 },
  happy: { tilt: -6, lift: 8, show: 0.0 },
  angry: { tilt: 24, lift: -6, show: 1 },
  smug: { tilt: -10, lift: 4, show: 1 },
  shocked: { tilt: -8, lift: 26, show: 1 },
  sad: { tilt: -22, lift: 6, show: 1 },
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

const Ball: React.FC<{
  c: Cast; x: number; y: number; d: number; face: number; talking: number; bump: number; lean: number;
  mood: string; moodP: number; prevMood: string; look: number; blink: boolean; shake: number; hop: number; dim: number;
}> = ({ c, x, y, d, face, talking, bump, lean, mood, moodP, prevMood, look, blink, shake, hop, dim }) => {
  const a = BROWS[prevMood] ?? BROWS.neutral, b = BROWS[mood] ?? BROWS.neutral;
  const mix = (k: "tilt" | "lift" | "show") => a[k] + (b[k] - a[k]) * moodP;
  const tilt = mix("tilt"), lift = mix("lift"), show = mix("show");
  const shocked = mood === "shocked" ? moodP : prevMood === "shocked" ? 1 - moodP : 0;
  const r = d / 2;
  const eyeY = -r * 0.12, eyeDX = r * 0.3, eyeShift = face * r * 0.16;
  const eyeRx = r * 0.17 * (1 + 0.15 * shocked), eyeRy = r * 0.21 * (1 + 0.2 * shocked) * (blink ? 0.08 : 1);
  const pupil = r * 0.075 * (1 - 0.35 * shocked);
  const open = talking;
  const smile = mood === "happy" || mood === "smug" ? 1 : mood === "sad" || mood === "angry" ? -1 : 0.3;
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
          return (
            <g key={side}>
              <ellipse cx={ex} cy={eyeY} rx={eyeRx} ry={eyeRy} fill="#FFFFFF" stroke="#141414" strokeWidth={d * 0.016} />
              {!blink && <circle cx={ex + look * eyeRx * 0.42} cy={eyeY + eyeRy * 0.12} r={pupil} fill="#141414" />}
              <rect x={ex - eyeRx * 1.05} y={eyeY - eyeRy - r * 0.13 - lift} width={eyeRx * 2.1} height={d * 0.03} rx={d * 0.015} fill="#141414"
                opacity={show} transform={`rotate(${-tilt * side} ${ex} ${eyeY - eyeRy - r * 0.12 - lift})`} />
            </g>
          );
        })}
        {open > 0.02 ? (
          <g transform={`translate(${eyeShift} ${r * 0.32})`}>
            <ellipse cx="0" cy="0" rx={r * (0.12 + 0.06 * open)} ry={r * (0.03 + 0.13 * open)} fill="#3A0C10" stroke="#141414" strokeWidth={d * 0.012} />
            <ellipse cx="0" cy={r * 0.06 * open} rx={r * 0.07 * open} ry={r * 0.04 * open} fill="#E2505F" />
          </g>
        ) : (
          <path d={`M ${eyeShift - r * 0.12} ${r * 0.3} Q ${eyeShift} ${r * (0.3 + 0.1 * smile)} ${eyeShift + r * 0.12} ${r * 0.3}`} stroke="#141414" strokeWidth={d * 0.016} fill="none" strokeLinecap="round" />
        )}
      </svg>
      <div style={{ position: "absolute", top: d + 6, left: -60, right: -60, display: "flex", justifyContent: "center" }}>
        <div style={{ background: "#FFFFFF", color: "#141414", fontWeight: 900, fontSize: 34, padding: "4px 20px", borderRadius: 16, textTransform: "uppercase", boxShadow: "0 8px 20px rgba(0,0,0,0.3)" }}>{c.name}</div>
      </div>
    </div>
  );
};

export const ChatLayer: React.FC<{ segments: Seg[]; fps: number; tl: unknown }> = ({ segments, fps, tl }) => {
  const f = useCurrentFrame();
  const t = f / fps;
  const cast = castOf(tl);
  const chat = segments.filter((s) => s.scene === "chat");
  if (!cast.length || !chat.length) return null;
  const cur = [...chat].reverse().find((s) => s.start <= t + 0.05) ?? chat[0];
  const idx = chat.indexOf(cur);
  const prev = idx > 0 ? chat[idx - 1] : undefined;
  const speaker = P(cur).who as string;
  const segF = Math.round(cur.start * fps);
  const moodP = spring({ frame: f - segF, fps, config: { damping: 14, stiffness: 160 } });
  const n = cast.length;
  const d = n > 2 ? 350 : 440;
  const xs = n === 1 ? [540] : n === 2 ? [285, 795] : [200, 540, 880];
  const enter = spring({ frame: f + 10, fps, config: { damping: 12, stiffness: 140, mass: 0.7 } });
  return (
    <AbsoluteFill>
      <Backdrop />
      {cast.map((c, i) => {
        const talkingSeg = speaker === c.id;
        // mond: open zolang een woord klinkt, op en neer in het ritme van de lettergrepen
        const w = talkingSeg ? cur.words.find((x) => t >= x.start - 0.02 && t <= x.end + 0.02) : undefined;
        const talking = w ? 0.45 + 0.55 * Math.abs(Math.sin((t - w.start) * 15)) : 0;
        const lastStart = talkingSeg ? [...cur.words].reverse().find((x) => x.start <= t)?.start : undefined;
        const bump = lastStart !== undefined && t < cur.end + 0.1 ? 0.05 * Math.exp(-(t - lastStart) * 9) : 0;
        const other = xs[(i + 1) % n] ?? 540;
        const face = n === 1 ? 0 : Math.sign(other - xs[i]);
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const pc: any = P(cur);
        const mood = talkingSeg ? pc.mood ?? "neutral" : pc.react ?? "neutral";
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const pp: any = prev ? P(prev) : {};
        const prevMood = prev ? (pp.who === c.id ? pp.mood ?? "neutral" : pp.react ?? "neutral") : "neutral";
        const lean = talkingSeg ? face * 4 * moodP : 0;
        const look = talkingSeg ? face : speaker ? Math.sign(xs[cast.findIndex((k) => k.id === speaker)] - xs[i]) || face : face;
        const blinkCycle = 100 + i * 23;
        const blink = (f + i * 37) % blinkCycle < 4;
        const sinceSeg = (f - segF) / fps;
        const shake = mood === "angry" && sinceSeg < 0.6 ? Math.sin(f * 2.6) * 9 * (1 - sinceSeg / 0.6) : 0;
        const hop = mood === "shocked" ? 70 * Math.max(0, Math.sin(Math.min(1, sinceSeg / 0.45) * Math.PI)) : 0;
        const idle = Math.sin((f + i * 20) / 18) * 6;
        const dropIn = interpolate(enter, [0, 1], [-260, 0]);
        return (
          <Ball key={c.id} c={c} x={xs[i]} y={1030 + idle + dropIn} d={d * (talkingSeg ? 1.04 : 1)} face={face} talking={talking} bump={bump} lean={lean}
            mood={mood} moodP={moodP} prevMood={prevMood} look={look} blink={blink} shake={shake} hop={hop} dim={talkingSeg ? 0 : 1} />
        );
      })}
    </AbsoluteFill>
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
  const size = String(cur.big).length > 18 ? 96 : 120;
  return (
    <div style={{ height: 1000, width: 1000, display: "flex", flexDirection: "column", alignItems: "center", paddingTop: 60 }}>
      <div style={{ opacity: Math.min(1, p * 2), transform: `scale(${interpolate(p, [0, 1], [1.5, 1])}) rotate(${interpolate(p, [0, 1], [-3, 0])}deg)` }}>
        <Big text={cur.big} size={size} />
      </div>
    </div>
  );
};
