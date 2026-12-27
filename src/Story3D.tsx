import { AbsoluteFill, Audio, Img, Sequence, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame } from "remotion";
import { useEffect, useState } from "react";
import timelineJson from "./timeline.json";
import { theme } from "./theme";
import { Captions } from "./Captions";
import { outline } from "./Headline";
import type { Seg } from "./Video";

/**
 * Format `story3d`: een 3D-verhaal uit Blender (scripts/blender_story.py) met landen als personages.
 * De verteller krijgt ondertitels, een personage dat praat krijgt een tekstballon die aan zijn hoofd vastzit.
 */
type Layout = {
  frames: Record<string, [number, number, number]>[]; // per personage: midden x, y en straal op het scherm
  sounds: { t: number; sfx: string; volume: number }[];
  money: { t: number; seg: number; stacks: { who: string; value: number }[]; prefix: string; suffix: string; digits: number; label: string }[];
  cuts: number[];
};
type Props = { who?: string; big?: string; at?: string };
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const tl = timelineJson as any;
const fps: number = tl.fps;
const segs = tl.segments as Seg[];
const props = (s: Seg) => s.props as Props;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const shadow = (w: number) => `${outline(w)}, 0 10px 26px rgba(0,0,0,0.5)`;
const norm = (w: string) => w.toLowerCase().replace(/[^a-z0-9]/g, "");
const yellow = (text: string) =>
  text.split(/(\*[^*]+\*)/).filter(Boolean).map((p, i) => (p.startsWith("*") ? <span key={i} style={{ color: theme.pop }}>{p.slice(1, -1)}</span> : <span key={i}>{p}</span>));
const bouncy = { damping: 11, stiffness: 240, mass: 0.6 };

const Bubble: React.FC<{ text: string; at: [number, number, number]; pop: number }> = ({ text, at: [x, y, r], pop }) => {
  const size = text.length < 12 ? 104 : text.length < 24 ? 80 : 66;
  const tip = Math.max(620, y - r - 14); // punt van het staartje, net boven het hoofd
  const mid = Math.max(400, Math.min(680, x));
  return (
    <div style={{ position: "absolute", left: mid, top: tip, transform: `translate(-50%, -100%) scale(${pop})`, transformOrigin: `calc(50% + ${x - mid}px) 100%`, paddingBottom: 44 }}>
      <div style={{ maxWidth: 740, width: "max-content", background: "#FFF", border: "8px solid #0A0F1E", borderRadius: 54, padding: "24px 44px 30px", color: "#0A0F1E", fontSize: size, fontWeight: 900, letterSpacing: -2, lineHeight: 1.02, textAlign: "center", boxShadow: "0 18px 40px rgba(0,0,0,0.35)" }}>{text}</div>
      <svg width={90} height={60} style={{ position: "absolute", bottom: -4, left: `calc(50% + ${Math.max(-230, Math.min(230, x - mid))}px - 45px)` }}>
        <path d="M14 0 L45 52 L76 0" fill="#FFF" stroke="#0A0F1E" strokeWidth={8} strokeLinejoin="round" />
        <rect x={10} y={-6} width={70} height={9} fill="#FFF" />
      </svg>
    </div>
  );
};

// Aantal tekens zonder de gele sterretjes: lange teksten krijgen kleinere letters, zodat ze op één regel (kop: twee) passen.
const plain = (s: string) => s.replace(/\*/g, "").length;

export const Story3D: React.FC = () => {
  const f = useCurrentFrame();
  const t = f / fps;
  const [layout, setLayout] = useState<Layout | null>(null);
  const [handle] = useState(() => delayRender("layout"));
  useEffect(() => {
    fetch(staticFile("plate/layout.json")).then((r) => r.json()).then((l) => { setLayout(l); continueRender(handle); });
  }, [handle]);
  if (!layout) return null;

  const row = layout.frames[Math.min(f, layout.frames.length - 1)];
  const i = layout.cuts.filter((c) => t >= c).length - 1;
  const seg = segs[i];
  const p = props(seg);
  const popAt = (from: number) => spring({ frame: f - Math.round(from * fps), fps, config: bouncy });
  const bigAt = p.big ? seg.words.find((w) => norm(w.word).startsWith(norm(p.at ?? "")))?.start ?? seg.start : 0;
  const money = layout.money.find((m) => m.seg === i);
  const dock = interpolate(t, [1.0, 1.35], [1, 0], clamp); // kop: eerst groot, daarna klein bovenaan

  return (
    <AbsoluteFill style={{ fontFamily: theme.font, background: "#5AA9F0" }}>
      <Img src={staticFile(`plate/${String(f).padStart(5, "0")}.jpg`)} style={{ width: 1080, height: 1920 }} />
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(3,12,40,0.40) 0%, transparent 18%, transparent 70%, rgba(3,12,40,0.40) 100%)" }} />

      {money && money.stacks.map((s) => {
        const [x, y, r] = row[s.who];
        const k = interpolate(t, [money.t - 0.1, money.t + 0.75], [0, 1], clamp);
        return k > 0 && (
          <div key={s.who} style={{ position: "absolute", left: Math.max(200, Math.min(880, x)), top: y - r - 24, transform: "translate(-50%, -100%)", color: s.value === Math.max(...money.stacks.map((q) => q.value)) ? theme.pop : "#FFF", fontSize: 92, fontWeight: 900, letterSpacing: -4, fontVariantNumeric: "tabular-nums", textShadow: shadow(8) }}>
            {money.prefix}{(s.value * k).toLocaleString("en-US", { minimumFractionDigits: money.digits, maximumFractionDigits: money.digits })}{money.suffix}
          </div>
        );
      })}

      {p.big && t >= bigAt && (
        <div style={{ position: "absolute", top: p.who ? 215 : 300, width: "100%", textAlign: "center", color: "#FFF", fontSize: Math.min(p.who ? 180 : 210, 1840 / plain(p.big)), whiteSpace: "nowrap",
          fontWeight: 900, letterSpacing: -9, textShadow: shadow(13), transform: `scale(${1.25 - 0.25 * popAt(bigAt)}) rotate(-3deg)` }}>{yellow(p.big)}</div>
      )}

      {p.who && t >= seg.start - 0.05 && !(i === segs.length - 1 && row[p.who][1] < -200) && <Bubble text={seg.text} at={row[p.who]} pop={popAt(seg.start - 0.05)} />}

      <div style={{ position: "absolute", top: interpolate(dock, [0, 1], [140, 118]), width: "100%", textAlign: "center", color: "#FFF", fontWeight: 900, letterSpacing: interpolate(dock, [0, 1], [-2, -5]), lineHeight: 0.96, fontSize: interpolate(dock, [0, 1], [64, plain(tl.headline) > 20 ? 114 : 134]), textShadow: shadow(interpolate(dock, [0, 1], [5, 11])), textTransform: "uppercase", padding: "0 40px", boxSizing: "border-box" }}>
        {yellow(tl.headline)}
      </div>

      {!p.who && <AbsoluteFill style={{ transform: money ? "translateY(250px)" : undefined }}><Captions segments={[seg]} fps={fps} /></AbsoluteFill>}
      <div style={{ position: "absolute", bottom: 40, width: "100%", textAlign: "center", color: "rgba(255,255,255,0.85)", fontSize: 24, fontWeight: 700, textShadow: "0 2px 6px #000" }}>
        Money, Mapped{money ? ` · ${money.label}, World Bank` : ""}
      </div>

      <Audio src={staticFile("voice.wav")} />
      <Audio src={staticFile(`music/${tl.music}.mp3`)} volume={(fr) => 0.14 * Math.min(1, (fr + 3) / 6)} />
      {layout.sounds.map((s, k) => (
        <Sequence key={k} from={Math.round(s.t * fps)} durationInFrames={60}><Audio src={staticFile(`sfx/${s.sfx}.wav`)} volume={s.volume * 0.75} /></Sequence>
      ))}
    </AbsoluteFill>
  );
};
