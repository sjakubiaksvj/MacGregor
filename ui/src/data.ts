import raw from "@findings";
import type { Findings, Hypothesis, Mode } from "./types";

/** findings.json is imported at build time and inlined into the HTML. */
export const F = raw as Findings;

export const HYP: Record<string, Hypothesis> = Object.fromEntries(F.hypotheses.map((h) => [h.id, h]));

export const PILLAR_TITLE: Record<string, string> = Object.fromEntries(F.pillars.map((p) => [p.id, p.title]));

/** Beliefs that a simple pivot table would call true, vs. what survives the controls. */
export function counts(mode: Mode) {
  const hs = F.hypotheses;
  if (mode === "raw") {
    return {
      holds: hs.filter((h) => h.raw_verdict === "Looks true").length,
      myths: 0,
      cannot: hs.filter((h) => h.raw_verdict === "Cannot test").length,
    };
  }
  return {
    holds: hs.filter((h) => h.tone === "driver" || h.tone === "partial").length,
    myths: hs.filter((h) => h.tone === "myth").length,
    cannot: hs.filter((h) => h.tone === "cannot").length,
  };
}

export const FLIPPED = F.hypotheses.filter((h) => h.flips).map((h) => h.id);
