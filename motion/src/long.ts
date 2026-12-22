import { registerRoot, Composition } from "remotion";
import React from "react";
import { LongDecide, dureeLong, type LongScript } from "./LongDecide";
const vide: LongScript = { titre: "", segments: [{ type: "fin", duree_voix: 3 }] };
registerRoot(() => React.createElement(Composition as any, { id: "LongDecide", component: LongDecide, width: 1920, height: 1080, fps: 30, durationInFrames: 90, defaultProps: vide,
  calculateMetadata: ({ props }: any) => ({ durationInFrames: dureeLong(props) }) }));
