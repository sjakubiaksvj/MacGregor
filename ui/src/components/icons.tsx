import type { SVGProps } from "react";
import type { Tone } from "@/types";

const base = { width: 14, height: 14, viewBox: "0 0 16 16", fill: "none", stroke: "currentColor", strokeWidth: 1.6, strokeLinecap: "round", strokeLinejoin: "round" } as const;

export const IconCheck = (p: SVGProps<SVGSVGElement>) => (
  <svg {...base} aria-hidden="true" {...p}><path d="M3 8.5l3.2 3L13 4.5" /></svg>
);
export const IconFlip = (p: SVGProps<SVGSVGElement>) => (
  <svg {...base} aria-hidden="true" {...p}><path d="M4 4l8 8M12 4l-8 8" /></svg>
);
export const IconUnknown = (p: SVGProps<SVGSVGElement>) => (
  <svg {...base} aria-hidden="true" {...p}><circle cx="8" cy="8" r="5.5" /><path d="M5 11L11 5" /></svg>
);
export const IconHalf = (p: SVGProps<SVGSVGElement>) => (
  <svg {...base} aria-hidden="true" {...p}><circle cx="8" cy="8" r="5.5" /><path d="M8 2.5v11" /></svg>
);
export const IconEye = (p: SVGProps<SVGSVGElement>) => (
  <svg {...base} aria-hidden="true" {...p}><path d="M1.5 8S4 3.5 8 3.5 14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8z" /><circle cx="8" cy="8" r="2" /></svg>
);
export const IconSearch = (p: SVGProps<SVGSVGElement>) => (
  <svg {...base} aria-hidden="true" {...p}><circle cx="7" cy="7" r="4.5" /><path d="M10.5 10.5L14 14" /></svg>
);
export const IconArrow = (p: SVGProps<SVGSVGElement>) => (
  <svg {...base} aria-hidden="true" {...p}><path d="M3 8h10M9 4l4 4-4 4" /></svg>
);
export const IconClose = (p: SVGProps<SVGSVGElement>) => (
  <svg {...base} aria-hidden="true" {...p}><path d="M4 4l8 8M12 4l-8 8" /></svg>
);
export const IconAnchor = (p: SVGProps<SVGSVGElement>) => (
  <svg {...base} viewBox="0 0 24 24" strokeWidth={1.7} aria-hidden="true" {...p}>
    <circle cx="12" cy="5" r="2.2" /><path d="M12 7.2V21M7.5 10.5h9M4 14c0 4 3.6 7 8 7s8-3 8-7" />
  </svg>
);

export function ToneIcon({ tone, ...p }: { tone: Tone | "raw" } & SVGProps<SVGSVGElement>) {
  if (tone === "driver") return <IconCheck {...p} />;
  if (tone === "myth") return <IconFlip {...p} />;
  if (tone === "partial") return <IconHalf {...p} />;
  if (tone === "raw") return <IconEye {...p} />;
  return <IconUnknown {...p} />;
}
