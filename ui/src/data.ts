import raw from "@findings";
import type { Findings, Hypothesis, Mode } from "./types";

/** findings.json is imported at build time and inlined into the HTML. */
export const F = raw as Findings;

export const HYP: Record<string, Hypothesis> = Object.fromEntries(F.hypotheses.map((h) => [h.id, h]));

export const PILLAR_TITLE: Record<string, string> = Object.fromEntries(F.pillars.map((p) => [p.id, p.title]));

/** Verdict counts after the like-for-like comparison (the tested result). */
export function verdictCounts() {
  const hs = F.hypotheses;
  return {
    confirmed: hs.filter((h) => h.tone === "driver").length,
    partly: hs.filter((h) => h.tone === "partial").length,
    wrongCause: hs.filter((h) => h.tone === "myth").length,
    cannot: hs.filter((h) => h.tone === "cannot").length,
  };
}

/** How many beliefs a simple pivot table of the export would call true. */
export const PIVOT_TRUE = F.hypotheses.filter((h) => h.raw_verdict === "Looks true").length;

/** Plain names for the two views. */
export const MODE_LABEL: Record<Mode, string> = { raw: "Simple pivot", controlled: "Like-for-like comparison" };

export const FLIPPED = F.hypotheses.filter((h) => h.flips).map((h) => h.id);
