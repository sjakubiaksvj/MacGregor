const nf0 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

export function pct(x: number | null | undefined, digits = 1): string {
  if (x === null || x === undefined || Number.isNaN(x)) return "—";
  return `${(x * 100).toFixed(digits)}%`;
}

/** A gap between two win rates, in plain words: "9.6 points" (direction is shown by the bars). */
export function pp(x: number | null | undefined): string {
  if (x === null || x === undefined) return "—";
  const v = Math.abs(x);
  return `${v < 0.05 ? "0.0" : v.toFixed(1)} points`;
}

/** Plain-language reading of a p-value for sales managers; the exact value stays in the tooltip. */
export function patternLabel(p: number | null | undefined): string {
  if (p === null || p === undefined) return "";
  if (p < 0.01) return "Clear pattern";
  if (p < 0.05) return "Weak pattern";
  return "Could be chance";
}

export function num(x: number | null | undefined): string {
  if (x === null || x === undefined) return "—";
  return nf0.format(x);
}

export function pLabel(p: number | null | undefined): string {
  if (p === null || p === undefined) return "";
  if (p < 0.0001) return "p < 0.0001";
  if (p < 0.001) return `p = ${p.toFixed(4)}`;
  return p < 0.1 ? `p = ${p.toFixed(3)}` : `p = ${p.toFixed(2)}`;
}

export function fmtOr(x: number | null | undefined): string {
  if (x === null || x === undefined) return "—";
  return x.toFixed(3);
}

/** "logit_quote_prem10" -> "Logit quote prem10" (readable stat keys). */
export function prettyKey(k: string): string {
  const s = k.replace(/_/g, " ").replace(/\bnc\b/, "(outside Compressors)").replace(/\bpp\b/, "pp");
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}
