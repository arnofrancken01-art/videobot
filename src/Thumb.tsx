import { AbsoluteFill } from "remotion";
import timeline from "./timeline.json";
import { theme } from "./theme";
import { outline } from "./Headline";
import { Ball } from "./scenes/Chat";

/**
 * Thumbnail voor lange video's (1280x720): twee landen als personages met een duidelijke emotie en hoogstens 4 woorden.
 * Leesbaar op een telefoon, waar een thumbnail maar een paar centimeter breed is.
 */
type Side = { flag: string; mood?: string; size?: number };
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const tl = timeline as any;
const flags: string[] = tl.cover?.flags ?? ["in"];
const spec: { text: string; left: Side; right: Side } = tl.thumb ?? {
  text: "Who *wins*?",
  left: { flag: flags[0], mood: "smug", size: 520 },
  right: { flag: flags[1] ?? "us", mood: "shocked", size: 400 },
};

const Side: React.FC<{ s: Side; face: number }> = ({ s, face }) => {
  const d = s.size ?? 460;
  const x = face > 0 ? Math.max(d * 0.42, 285) : 1280 - Math.max(d * 0.42, 285);
  const m = s.mood ?? "neutral";
  return <Ball c={{ id: `${s.flag}${face}`, flag: s.flag, name: "" }} x={x} y={735 - d * 0.5} d={d} face={face} talking={0} bump={0} lean={face * -4} mood={m} moodP={1} prevMood={m} look={0} blink={false} shake={0} hop={0} dim={0} tag={0} />;
};

export const Thumb: React.FC = () => {
  const len = spec.text.replace(/\*/g, "").length;
  return (
    <AbsoluteFill style={{ fontFamily: theme.font, background: "radial-gradient(circle at 50% 62%, #48B7FF 0%, #1267D8 55%, #062A78 100%)" }}>
      <AbsoluteFill style={{ opacity: 0.16, background: "repeating-conic-gradient(from 0deg at 50% 62%, #FFF 0deg 9deg, transparent 9deg 18deg)" }} />
      <Side s={spec.left} face={1} />
      <Side s={spec.right} face={-1} />
      <div style={{ position: "absolute", top: 26, width: "100%", textAlign: "center", color: "#FFF", fontWeight: 900, fontSize: Math.min(178, 1900 / len), letterSpacing: -5, lineHeight: 1, whiteSpace: "nowrap", textTransform: "uppercase", textShadow: `${outline(12)}, 0 16px 36px rgba(0,0,0,0.6)` }}>
        {spec.text.split(/(\*[^*]+\*)/).filter(Boolean).map((p, i) => <span key={i} style={{ color: p.startsWith("*") ? theme.pop : undefined }}>{p.replace(/\*/g, "")}</span>)}
      </div>
    </AbsoluteFill>
  );
};
