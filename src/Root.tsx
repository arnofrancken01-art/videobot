import { Composition, Still } from "remotion";
import { Thumb } from "./Thumb";
import { Video } from "./Video";
import { Stack3D } from "./Stack3D";
import { Story3D } from "./Story3D";
import { Fit } from "./Fit";
import timeline from "./timeline.json";

export const Root: React.FC = () => (
  <>
  <Still id="Thumb" component={Thumb} width={1280} height={720} />
  <Composition
    id="Short"
    component={{ stack3d: Stack3D, story3d: Story3D, fit: Fit }[(timeline as { format?: string }).format as "stack3d"] ?? Video}
    durationInFrames={timeline.durationInFrames}
    fps={timeline.fps}
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    width={(timeline as any).long ? 1920 : 1080}
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    height={(timeline as any).long ? 1080 : 1920}
  />
  </>
);
