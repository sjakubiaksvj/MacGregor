import { F } from "@/data";
import type { ExploreDim } from "@/types";

/** The decided quotes as typed columns, decoded once from the packed strings in findings.json. */
const E = F.explore;
export const N = E.n;
export const DIMS: ExploreDim[] = E.dims;
export const DIM: Record<string, ExploreDim> = Object.fromEntries(DIMS.map((d) => [d.key, d]));
export const ACCOUNTS = E.accounts;
export const ACCOUNT_DIM: ExploreDim = { key: "account", label: "Account", values: ACCOUNTS.map((a) => a.name), belief: "H4", note: null };

function decode(s: string, width = 1): Uint16Array {
  const out = new Uint16Array(N);
  for (let i = 0; i < N; i++) out[i] = parseInt(s.slice(i * width, i * width + width), 36);
  return out;
}

export const COLS: Record<string, Uint16Array> = Object.fromEntries(
  Object.entries(E.cols).map(([k, v]) => [k, decode(v, k === "account" ? 2 : 1)]),
);
const WON = COLS.won;

/** Selected value indexes per dimension; a dimension that is absent or empty is not filtered. */
export type Filters = Record<string, number[]>;

export interface Tally {
  n: Int32Array;
  w: Int32Array;
}

/** Quotes and wins per value of `key`, counting only quotes that pass every filter except those in `skip`. */
export function tally(filters: Filters, key: string, size: number, skip: string[] = [key]): Tally {
  const active = Object.entries(filters).filter(([k, v]) => v.length && !skip.includes(k));
  const sets = active.map(([k, v]) => {
    const m = new Uint8Array(k === "account" ? ACCOUNTS.length : DIM[k].values.length);
    v.forEach((x) => (m[x] = 1));
    return [COLS[k], m] as const;
  });
  const col = COLS[key];
  const n = new Int32Array(size);
  const w = new Int32Array(size);
  rows: for (let i = 0; i < N; i++) {
    for (const [c, m] of sets) if (!m[c[i]]) continue rows;
    n[col[i]]++;
    w[col[i]] += WON[i];
  }
  return { n, w };
}

/** Office × product line in one pass (for the heat map). */
export function tally2(filters: Filters, a: string, b: string): { n: Int32Array; w: Int32Array; nb: number } {
  const nb = DIM[b].values.length;
  const active = Object.entries(filters).filter(([k, v]) => v.length && k !== a && k !== b);
  const sets = active.map(([k, v]) => {
    const m = new Uint8Array(k === "account" ? ACCOUNTS.length : DIM[k].values.length);
    v.forEach((x) => (m[x] = 1));
    return [COLS[k], m] as const;
  });
  const ca = COLS[a];
  const cb = COLS[b];
  const n = new Int32Array(DIM[a].values.length * nb);
  const w = new Int32Array(n.length);
  rows: for (let i = 0; i < N; i++) {
    for (const [c, m] of sets) if (!m[c[i]]) continue rows;
    const j = ca[i] * nb + cb[i];
    n[j]++;
    w[j] += WON[i];
  }
  return { n, w, nb };
}

export function selectionTotals(filters: Filters): { n: number; w: number } {
  const t = tally(filters, "won", 2, []);
  return { n: t.n[0] + t.n[1], w: t.w[1] };
}

/** Fewer quotes than this and a win rate is shown greyed out, as too few to read. */
export const MIN_N = 30;

// ---------------------------------------------------------------------------
// "Type what you want to see": a small, deterministic phrase parser (no AI, no network).
// ---------------------------------------------------------------------------

const PHRASES: Array<[string, string, number[]]> = [];
const add = (dim: string, idx: number[], ...words: string[]) => words.forEach((w) => PHRASES.push([w, dim, idx]));

DIM.office.values.forEach((v, i) => {
  const [code, name] = v.split(" · ");
  add("office", [i], code.toLowerCase(), name.toLowerCase());
  if (name.includes("&")) name.toLowerCase().split(" & ").forEach((part) => add("office", [i], part));
});
add("office", [DIM.office.values.findIndex((v) => v.includes("Americas"))], "america", "usa", "us office");
const office = (name: string) => DIM.office.values.findIndex((v) => v.includes(name));
add("office", [office("Europe North")], "nordics", "north europe", "northern europe");
add("office", [office("Europe South")], "south europe", "southern europe", "mediterranean");
add("office", [office("Europe North"), office("Europe South")], "europe", "european");
add("office", [office("Singapore"), office("China"), office("Japan")], "asia", "asian");
add("office", [office("China"), office("Japan")], "north asia", "far east");
add("product", [0], "spare parts", "spares", "standard spare parts");
add("product", [0], "parts"); // only when no other product line was named (see parseQuery)
add("product", [1], "express", "express spare parts", "urgent");
add("product", [2], "service package", "service packages", "service");
add("product", [3], "compressors", "compressor");
add("tier", [0], "priority", "tier a", "a accounts", "a-accounts", "key accounts");
add("tier", [1], "grow", "tier b", "b accounts", "b-accounts");
add("tier", [2], "recurring", "tier c", "c accounts", "c-accounts");
add("tier", [3], "tier d", "d accounts", "d-accounts");
add("tier", [4], "unclassified");
DIM.year.values.forEach((v, i) => add("year", [i], v.toLowerCase()));
add("price", [2, 3], "expensive", "above usual", "overpriced", "premium", "high price", "pricey");
add("price", [3], "10% above", "very expensive");
add("price", [0], "cheap", "below usual", "low price");
add("price", [1], "usual price", "normal price");
add("days", [0], "fast", "quick", "same week", "fast answer");
add("days", [2, 3], "slow", "late", "slow answer");
add("days", [4], "not logged", "no request date");
add("lines", [0], "single line", "one line", "1 line");
add("lines", [3], "complex", "many lines", "long quotes", "11+ lines");
add("value", [0], "small", "smallest");
add("value", [4], "large", "big", "biggest", "largest");
add("prior", [0], "new customer", "new customers", "first-time", "first time", "first-time buyers", "new");
add("prior", [4], "loyal", "regular", "repeat", "regulars", "existing customers");
PHRASES.sort((a, b) => b[0].length - a[0].length);

const STOP = new Set(
  "in the and for with of quotes quote show me from at on to our by all vs what how is are which where we do lose win wins won rate rates offices office accounts customers customer".split(" "),
);

export interface Parsed {
  filters: Filters;
  understood: Array<{ dim: string; text: string }>;
  unknown: string[];
  /** Leftover words matched against customer names (shown as such, never silently). */
  accountText?: string;
}

export function parseQuery(q: string): Parsed {
  let rest = ` ${q.toLowerCase().replace(/[,;.!?]/g, " ").replace(/\s+/g, " ")} `;
  const filters: Filters = {};
  const understood: Parsed["understood"] = [];
  for (const [phrase, dim, idx] of PHRASES) {
    const re = new RegExp(`(^|\\s)${phrase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?=\\s)`);
    if (!re.test(rest)) continue;
    rest = rest.replace(re, " ");
    if (phrase === "parts" && filters.product) continue; // "compressor parts" means compressors
    filters[dim] = Array.from(new Set([...(filters[dim] ?? []), ...idx])).sort((a, b) => a - b);
    understood.push({ dim, text: phrase });
  }
  // Anything left: try it as part of an account name.
  const left = rest.split(" ").filter((w) => w.length > 0 && !STOP.has(w));
  const unknown: string[] = [];
  const phrase = left.join(" ");
  if (phrase.length >= 3) {
    const hits = ACCOUNTS.map((a, i) => [a, i] as const).filter(([a]) => `${a.name} ${a.group}`.toLowerCase().includes(phrase));
    if (hits.length && hits.length <= 25) {
      filters.account = hits.map(([, i]) => i);
      return { filters, understood, unknown, accountText: `customer name contains “${phrase}” (${hits.length} account${hits.length > 1 ? "s" : ""})` };
    }
    unknown.push(...left);
  } else unknown.push(...left);
  return { filters, understood, unknown };
}

// ---------------------------------------------------------------------------
// Filters in the address (letters and digits only, so it survives inside a Claude artifact):
// one letter per dimension (a = office, b = product line, ...) followed by its value digits; "z" + two base-36
// characters per account. {office: [7, 2], product: [3]} -> "a27b3".
// ---------------------------------------------------------------------------

const LETTER = "abcdefghi";

export function encodeFilters(f: Filters): string {
  let out = "";
  DIMS.forEach((d, k) => {
    const v = f[d.key];
    if (v?.length) out += LETTER[k] + v.map((x) => x.toString(10)).join("");
  });
  if (f.account?.length) out += `z${f.account.map((x) => x.toString(36).padStart(2, "0")).join("")}`;
  return out;
}

export function isFilterCode(s: string): boolean {
  return /^(?:[a-i][0-9]+)*(?:z(?:[0-9a-z]{2})+)?$/.test(s) && s.length > 1;
}

export function decodeFilters(code: string): Filters {
  const f: Filters = {};
  if (!code || !isFilterCode(code)) return f;
  const z = code.indexOf("z");
  const main = z >= 0 ? code.slice(0, z) : code;
  for (const m of main.matchAll(/([a-i])([0-9]+)/g)) {
    const d = DIMS[LETTER.indexOf(m[1])];
    const vals = [...m[2]].map(Number).filter((x) => x < d.values.length);
    if (vals.length) f[d.key] = [...new Set(vals)].sort((a, b) => a - b);
  }
  if (z >= 0) {
    const acc = code.slice(z + 1).match(/.{2}/g)?.map((x) => parseInt(x, 36)).filter((x) => x < ACCOUNTS.length) ?? [];
    if (acc.length) f.account = [...new Set(acc)];
  }
  return f;
}
