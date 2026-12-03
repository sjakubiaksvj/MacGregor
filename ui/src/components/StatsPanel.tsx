import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table";
import { F } from "@/data";
import { fmtOr, isRecord, num, pct, pLabel, pp, prettyKey } from "@/lib/format";
import type { Breakdowns, SegmentRow } from "@/types";

const RATE_KEY = /(rate|share|coverage|family_min|family_max)/;

function fmtScalar(key: string, v: unknown): string {
  if (typeof v === "boolean") return v ? "yes" : "no";
  if (typeof v === "number") {
    if (RATE_KEY.test(key) && v >= 0 && v <= 1) return pct(v);
    if (Number.isInteger(v)) return num(v);
    return Math.abs(v) >= 100 ? num(v) : String(Number(v.toFixed(4)));
  }
  if (v === null || v === undefined) return "—";
  return String(v);
}

function termName(term: string): string {
  const pretty = F.models.pretty_terms[term];
  if (pretty) return pretty;
  const m = term.match(/\[T\.(.+)\]$/);
  return m ? m[1] : term;
}

function testLine(v: Record<string, unknown>): string {
  const p = pLabel(v.p_value as number | null);
  switch (v.test) {
    case "chi-square":
      return `χ² = ${v.chi2}, df ${v.dof}, ${p}${v.cramers_v !== undefined ? `, Cramér's V ${v.cramers_v}` : ""}`;
    case "likelihood ratio":
      return `LR = ${v.lr_stat}, df ${v.dof}, ${p}`;
    case "Spearman":
      return `ρ = ${v.rho}, n = ${num(v.n as number)}, ${p}`;
    case "two-proportion z":
      return `difference ${Math.abs(Number(v.gap_pp)).toFixed(1)} points, z = ${v.z}, ${p}`;
    default:
      return p;
  }
}

/** Every statistic computed for a belief, rendered generically from findings.json. */
export function StatsPanel({ stats }: { stats: Record<string, unknown> }) {
  const terms: Array<[string, Record<string, unknown>]> = [];
  const tests: Array<[string, Record<string, unknown>]> = [];
  const scalars: Array<[string, unknown]> = [];
  const maps: Array<[string, Record<string, unknown>]> = [];
  const lists: Array<[string, Array<Record<string, unknown>>]> = [];

  for (const [k, v] of Object.entries(stats)) {
    if (Array.isArray(v)) {
      if (v.length && isRecord(v[0])) lists.push([k, v as Array<Record<string, unknown>>]);
    } else if (isRecord(v)) {
      if ("odds_ratio" in v) terms.push([k, v]);
      else if ("test" in v) tests.push([k, v]);
      else if (Object.values(v).every((x) => isRecord(x) && "odds_ratio" in x)) {
        for (const [kk, vv] of Object.entries(v)) terms.push([`${k} · ${kk}`, vv as Record<string, unknown>]);
      } else maps.push([k, v]);
    } else scalars.push([k, v]);
  }

  return (
    <div className="space-y-6">
      {terms.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold text-ink">Model terms (odds ratios, 95% CI)</h4>
          <Table>
            <THead>
              <Tr>
                <Th>Term</Th>
                <Th className="text-right">Odds ratio</Th>
                <Th className="text-right">95% CI</Th>
                <Th className="text-right">p</Th>
              </Tr>
            </THead>
            <TBody>
              {terms.map(([k, t]) => (
                <Tr key={k}>
                  <Td>
                    <div className="text-ink">{prettyKey(k)}</div>
                    <div className="font-mono text-[11px] text-ink-3">{termName(String(t.term))}</div>
                  </Td>
                  <Td className="text-right font-semibold text-ink">{fmtOr(t.odds_ratio as number)}</Td>
                  <Td className="text-right">
                    {fmtOr(t.or_ci_low as number)}–{fmtOr(t.or_ci_high as number)}
                  </Td>
                  <Td className="text-right whitespace-nowrap">{pLabel(t.p_value as number)}</Td>
                </Tr>
              ))}
            </TBody>
          </Table>
        </div>
      )}

      {tests.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold text-ink">Tests</h4>
          <dl className="divide-y divide-line border-y border-line text-sm">
            {tests.map(([k, v]) => (
              <div key={k} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] gap-3 py-2">
                <dt className="text-ink-2">
                  {prettyKey(k)} <span className="font-mono text-[11px] text-ink-3">({String(v.test)})</span>
                </dt>
                <dd className="font-mono text-[12.5px] text-ink">{testLine(v)}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      {(scalars.length > 0 || maps.length > 0) && (
        <div>
          <h4 className="mb-2 text-sm font-semibold text-ink">Figures</h4>
          <dl className="grid grid-cols-1 gap-x-6 text-sm sm:grid-cols-2">
            {scalars.map(([k, v]) => (
              <div key={k} className="flex items-baseline justify-between gap-3 border-b border-line py-1.5">
                <dt className="text-ink-2">{prettyKey(k)}</dt>
                <dd className="font-semibold text-ink">{fmtScalar(k, v)}</dd>
              </div>
            ))}
          </dl>
          {maps.map(([k, m]) => (
            <div key={k} className="mt-4">
              <div className="mb-1 text-[13px] text-ink-2">{prettyKey(k)}</div>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(m).map(([kk, vv]) => (
                  <span key={kk} className="rounded-[3px] border border-line bg-card px-2 py-0.5 text-xs text-ink-2">
                    {kk}: <span className="font-semibold text-ink">{fmtScalar(k, vv)}</span>
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {lists.map(([k, rows]) => {
        const cols = Object.keys(rows[0]);
        return (
          <div key={k}>
            <h4 className="mb-2 text-sm font-semibold text-ink">{prettyKey(k)}</h4>
            <Table>
              <THead>
                <Tr>
                  {cols.map((c) => (
                    <Th key={c} className={typeof rows[0][c] === "number" ? "text-right" : ""}>
                      {c.replace(/_/g, " ")}
                    </Th>
                  ))}
                </Tr>
              </THead>
              <TBody>
                {rows.slice(0, 12).map((r, i) => (
                  <Tr key={i}>
                    {cols.map((c) => (
                      <Td key={c} className={typeof r[c] === "number" ? "text-right" : "text-ink"}>
                        {fmtScalar(c, r[c])}
                      </Td>
                    ))}
                  </Tr>
                ))}
              </TBody>
            </Table>
          </div>
        );
      })}
    </div>
  );
}

function rateCell(rate: number | null | undefined, n: number | undefined) {
  return (
    <span>
      <span className="font-semibold text-ink">{pct(rate)}</span>
      <span className="ml-1.5 font-mono text-[11px] text-ink-3">{n !== undefined ? `n=${num(n)}` : ""}</span>
    </span>
  );
}

function SegmentTable({ title, rows, bd }: { title: string; rows: SegmentRow[]; bd: Breakdowns }) {
  const paired = rows.some((r) => r.a_win_rate !== undefined);
  return (
    <div>
      <h4 className="mb-2 text-sm font-semibold text-ink">{title}</h4>
      <Table>
        <THead>
          <Tr>
            <Th>Segment</Th>
            {paired ? (
              <>
                <Th>{bd.a_label}</Th>
                <Th>{bd.b_label}</Th>
                <Th className="text-right">Gap</Th>
              </>
            ) : (
              <Th>{bd.a_label || "Rate"}</Th>
            )}
          </Tr>
        </THead>
        <TBody>
          {rows.map((r) => (
            <Tr key={r.segment} className={r.small_sample ? "opacity-60" : ""}>
              <Td className="text-ink">
                {r.segment}
                {r.small_sample && <span className="ml-1.5 font-mono text-[10.5px] text-ink-3">small sample</span>}
              </Td>
              {paired ? (
                <>
                  <Td>{rateCell(r.a_win_rate, r.a_n)}</Td>
                  <Td>{rateCell(r.b_win_rate, r.b_n)}</Td>
                  <Td className="text-right whitespace-nowrap">
                    {pp(r.gap_pp)}
                  </Td>
                </>
              ) : (
                <Td>{rateCell(r.win_rate, r.n)}</Td>
              )}
            </Tr>
          ))}
        </TBody>
      </Table>
    </div>
  );
}

export function BreakdownTables({ bd }: { bd: Breakdowns }) {
  return (
    <div className="grid gap-6">
      <SegmentTable title="By product line (service package)" rows={bd.service_package} bd={bd} />
      <SegmentTable title="By sales office (plant)" rows={bd.plant} bd={bd} />
    </div>
  );
}
