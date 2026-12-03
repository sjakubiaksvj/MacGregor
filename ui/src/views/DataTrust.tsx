import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table";
import { F, HYP } from "@/data";
import { fmtOr, isRecord, num, pct, pLabel, prettyKey } from "@/lib/format";

const SEVERITY_TONE: Record<string, "myth" | "partial" | "cannot"> = { critical: "myth", high: "partial", medium: "cannot", low: "cannot" };

const S16 = HYP.H16.stats as Record<string, number>;

const LIMITS = [
  `Win rates leave out the ${num(S16.abandoned)} quotes that ended with no decision and the ${num(S16.open)} still open. Counting the abandoned ones as losses would give ${pct(S16.win_rate_if_abandoned_counted_as_lost)} instead of ${pct(F.meta.baseline_win_rate)}; Compressors would still trail every other product line.`,
  "Like for like means alike in what the export records: price, size, line count, product line, account tier and office. Anything not recorded, such as a competitor's offer, cannot be held equal.",
  "No competitor prices, competitor identity, quoted lead time or salesperson ID in the export.",
  "Stock is one snapshot taken after every quote was decided, so it cannot show availability at quote time.",
  "Loss reasons are picked after the fact and are blank or 'not defined' for about half of Closed Lost quotes.",
  "Account tiers are today's classification, not the tier on the day of each quote.",
  "Everything here is an association in observational data. None of it is a controlled experiment.",
  "The data is synthetic (made up for the assignment), so the numbers illustrate the method, not MacGregor's business.",
];

function fmtVal(k: string, v: unknown) {
  if (typeof v === "number") return /share|rate|multiplier/.test(k) && v <= 1 ? `${(v * 100).toFixed(1)}%` : Number.isInteger(v) ? num(v) : String(v);
  if (Array.isArray(v)) return v.join(", ");
  return String(v);
}

function Numbers({ numbers }: { numbers: Record<string, unknown> }) {
  const entries = Object.entries(numbers).filter(([, v]) => typeof v === "number" || (typeof v === "string" && v.length <= 40) || Array.isArray(v));
  const nested = Object.entries(numbers).filter(([, v]) => isRecord(v)) as Array<[string, Record<string, unknown>]>;
  return (
    <dl className="mt-3 grid grid-cols-1 gap-x-5 text-[12.5px] sm:grid-cols-2">
      {entries.map(([k, v]) => (
        <div key={k} className="flex items-baseline justify-between gap-3 border-b border-line py-1">
          <dt className="text-ink-3">{prettyKey(k)}</dt>
          <dd className="font-mono text-ink">{fmtVal(k, v)}</dd>
        </div>
      ))}
      {nested.map(([k, m]) => (
        <div key={k} className="col-span-full py-1.5">
          <dt className="text-ink-3">{prettyKey(k)}</dt>
          <dd className="mt-1 flex flex-wrap gap-1.5">
            {Object.entries(m).map(([kk, vv]) => (
              <span key={kk} className="rounded-[3px] border border-line bg-canvas px-1.5 py-0.5 font-mono text-[11px] text-ink-2">
                {kk}: {fmtVal(kk, vv)}
              </span>
            ))}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function DataTrust() {
  const m = F.meta;
  const main = F.models.main;
  return (
    <div className="pt-10 pb-6 sm:pt-14">
      <p className="font-mono text-[11px] tracking-[0.08em] text-ink-3 uppercase">Can you trust these numbers?</p>
      <h1 className="mt-3 font-serif text-[40px] leading-[1.05] font-medium text-navy sm:text-[48px]">Data Trust &amp; Hygiene</h1>
      <p className="mt-3 max-w-[66ch] text-[16px] leading-7 text-ink-2">
        A careless join copies every quote line about four times, and the export hides six more problems, several of which would change the answer on
        their own. This page shows what was found, what was done, and the models behind the like-for-like comparison, so an analyst can check the work.
      </p>

      <Card className="mt-8 p-5">
        <div className="font-mono text-[10.5px] tracking-[0.08em] text-ink-3 uppercase">Outcome definition</div>
        <p className="mt-1.5 text-[15px] leading-7 text-ink">{m.outcome_definition}</p>
        <p className="mt-2 text-[13px] text-ink-3">
          Two analysis tables, never one flat join: <span className="font-mono text-ink-2">clean_quotes</span> ({num(m.quotes)} rows) and{" "}
          <span className="font-mono text-ink-2">clean_part_lines</span> (deduplicated part lines, charges removed).
        </p>
      </Card>

      <section className="mt-12 border-t-2 border-navy pt-5">
        <h2 className="font-serif text-[27px] font-medium text-navy">What counts as a win, the join fan-out, and five more problems</h2>
        <div className="mt-5 grid gap-4 lg:grid-cols-2" data-testid="data-traps">
          {F.data_traps.map((t, i) => (
            <Card key={t.id} className="p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="font-mono text-[11px] text-ink-3">TRAP {String(i + 1).padStart(2, "0")}</div>
                  <h3 className="mt-1 text-[17px] font-semibold text-ink">{t.title}</h3>
                </div>
                <Badge tone={SEVERITY_TONE[t.severity] ?? "cannot"}>{t.severity}</Badge>
              </div>
              <p className="mt-3 text-[14px] leading-6 text-ink-2">
                <span className="font-medium text-ink">Found: </span>
                {t.what}
              </p>
              <p className="mt-2 text-[14px] leading-6 text-ink-2">
                <span className="font-medium text-ink">Fix: </span>
                {t.fix}
              </p>
              <details className="mt-2">
                <summary className="cursor-pointer text-xs font-medium text-steel select-none hover:underline">Key numbers</summary>
                <Numbers numbers={t.numbers} />
              </details>
            </Card>
          ))}
        </div>
      </section>

      <section className="mt-12 border-t-2 border-navy pt-5">
        <h2 className="font-serif text-[27px] font-medium text-navy">Where AI was used, and how it is checked</h2>
        <div className="mt-5 grid gap-4 md:grid-cols-3">
          {Object.entries(m.ai_provenance).map(([k, v]) => (
            <Card key={k} className="p-5">
              <div className="font-mono text-[11px] text-ink-3">{k.replace(/_/g, " ")}</div>
              <p className="mt-2 text-[14px] leading-6 text-ink-2">{v}</p>
            </Card>
          ))}
        </div>
        <p className="mt-3 text-[13px] leading-6 text-ink-3">
          Narratives in this build: {m.narrative_source} Statistics fingerprint <span className="font-mono">{m.facts_hash}</span>.
        </p>
      </section>

      <section className="mt-12 border-t-2 border-navy pt-5">
        <h2 className="font-serif text-[27px] font-medium text-navy">The model behind the like-for-like comparison</h2>
        <p className="mt-2 max-w-[70ch] text-[14px] leading-6 text-ink-2">
          Logistic regression on {num(main.n)} decided quotes (pseudo-R² {main.pseudo_r2.toFixed(3)}). How to read the odds ratio: 1.00 means no effect,
          0.80 means the odds of winning are 20% lower for each step, 1.20 means 20% higher. The steps are 10% above the part's usual price, and each
          doubling of lines or value. The cards translate these into win rates.
        </p>
        <Card className="mt-4 p-4">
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
              {main.terms.map((t) => (
                <Tr key={t.term}>
                  <Td className="text-ink">{F.models.pretty_terms[t.term] ?? t.term}</Td>
                  <Td className="text-right font-semibold text-ink">{fmtOr(t.odds_ratio)}</Td>
                  <Td className="text-right">
                    {fmtOr(t.or_ci_low)}–{fmtOr(t.or_ci_high)}
                  </Td>
                  <Td className="text-right whitespace-nowrap">{pLabel(t.p_value)}</Td>
                </Tr>
              ))}
            </TBody>
          </Table>
          <p className="mt-3 font-mono text-[11px] break-all text-ink-3">{main.formula}</p>
        </Card>

        <Card className="mt-4 p-4">
          <h3 className="mb-2 text-sm font-semibold text-ink">Likelihood-ratio tests</h3>
          <Table>
            <THead>
              <Tr>
                <Th>Question</Th>
                <Th className="text-right">LR</Th>
                <Th className="text-right">df</Th>
                <Th className="text-right">p</Th>
              </Tr>
            </THead>
            <TBody>
              {Object.entries(F.models.lr_tests).map(([k, v]) => (
                <Tr key={k}>
                  <Td className="text-ink">{prettyKey(k)}</Td>
                  <Td className="text-right">{v.lr_stat}</Td>
                  <Td className="text-right">{v.dof}</Td>
                  <Td className="text-right whitespace-nowrap">{pLabel(v.p_value)}</Td>
                </Tr>
              ))}
            </TBody>
          </Table>
        </Card>
      </section>

      <section className="mt-12 border-t-2 border-navy pt-5">
        <h2 className="font-serif text-[27px] font-medium text-navy">What this data cannot say</h2>
        <ul className="mt-4 max-w-[78ch] space-y-2 text-[14.5px] leading-6 text-ink-2">
          {LIMITS.map((l) => (
            <li key={l} className="flex gap-2.5">
              <span className="mt-[9px] h-[5px] w-[5px] shrink-0 bg-fog" aria-hidden="true" />
              {l}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
