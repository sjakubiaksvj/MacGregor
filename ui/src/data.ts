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

/** The three answer groups the overview is organised by (tone → plain heading). */
export const GROUPS = [
  {
    id: "true",
    tones: ["driver", "partial"],
    title: "True: act on these",
    short: "true",
    blurb: "The pattern holds even when similar quotes are compared with each other.",
  },
  {
    id: "other-cause",
    tones: ["myth"],
    title: "Real gap, but something else causes it",
    short: "real gap, other cause",
    blurb: "The numbers do differ, but not for the reason sales give. Acting on the belief itself would not help.",
  },
  {
    id: "cannot",
    tones: ["cannot"],
    title: "Can't tell from this data yet",
    short: "can't tell yet",
    blurb: "The export does not record what we would need. Each card says what is missing.",
  },
] as const;

export function groupOf(h: Hypothesis) {
  return GROUPS.find((g) => (g.tones as readonly string[]).includes(h.tone)) ?? GROUPS[2];
}
