import NumberFlow from "@number-flow/react";
import { BeliefCard } from "@/components/BeliefCard";
import { F, HYP, MODE_LABEL, verdictCounts } from "@/data";
import { num, pct } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Mode } from "@/types";

const ONE_DP = { minimumFractionDigits: 1, maximumFractionDigits: 1 } as const;

function Stat({ label, children, note, className }: { label: string; children: React.ReactNode; note?: string; className?: string }) {
  return (
    <div className={cn("flex flex-col justify-between gap-2 p-4", className)}>
      <div className="text-[12.5px] text-ink-3">{label}</div>
      <div className="text-[30px] leading-none font-semibold text-navy">{children}</div>
      {note && <div className="text-xs text-ink-3">{note}</div>}
    </div>
  );
}

export function Findings({ mode, onOpen, onMode }: { mode: Mode; onOpen: (id: string) => void; onMode: (m: Mode) => void }) {
  const m = F.meta;
  const c = verdictCounts();
  const s16 = HYP.H16.stats as Record<string, number>;
  return (
    <>
      <section className="pt-10 pb-10 sm:pt-14">
        <p className="font-mono text-[11px] tracking-[0.08em] text-ink-3 uppercase">
          Quote win/loss audit · data extract {m.data_extract_date} · {num(m.quotes)} quotes
        </p>
        <h1 className="mt-3 max-w-[20ch] font-serif text-[40px] leading-[1.04] font-medium text-navy sm:text-[52px]">{m.title}</h1>
        <p className="mt-3 max-w-[60ch] font-serif text-[19px] leading-snug text-ink-2 sm:text-[21px]">{m.subtitle}.</p>

        <div className="mt-9 grid gap-8 lg:grid-cols-[1.35fr_1fr]">
          <div>
            <h2 className="mb-2 font-mono text-[11px] tracking-[0.08em] text-ink-3 uppercase">Executive summary</h2>
            <p className="text-[16px] leading-7 text-ink" data-testid="executive-summary">
              {F.executive_summary}
            </p>
            <p className="mt-4 text-[13.5px] leading-6 text-ink-3">
              Every belief is shown twice. <strong className="font-semibold text-ink-2">{MODE_LABEL.raw}</strong> is what a simple pivot table of the export
              suggests. <strong className="font-semibold text-ink-2">{MODE_LABEL.controlled}</strong> compares quotes that are alike in price, size, product line,
              account and office, so one factor is not blamed for another.{" "}
              <button type="button" className="cursor-pointer font-medium text-steel underline-offset-4 hover:underline" onClick={() => onMode(mode === "raw" ? "controlled" : "raw")}>
                {mode === "raw" ? "Show the like-for-like comparison" : "Show the simple pivot"}
              </button>
            </p>
          </div>
          <div className="grid grid-cols-2 self-start rounded-[3px] border border-line bg-card [&>*:nth-child(-n+2)]:border-b [&>*:nth-child(odd)]:border-r [&>*]:border-line">
            <Stat
              label="Win rate (won ÷ won + lost)"
              note={`${num(m.won_quotes)} won of ${num(m.decided_quotes)} decided. ${num(s16.abandoned)} abandoned and ${num(s16.open)} open quotes are left out; counting abandoned as lost would give ${pct(s16.win_rate_if_abandoned_counted_as_lost)}.`}
            >
              <NumberFlow value={Number((m.baseline_win_rate * 100).toFixed(1))} format={ONE_DP} suffix="%" locales="en-US" />
            </Stat>
            <Stat label="Beliefs confirmed" note={`of ${m.n_hypotheses} tested${c.partly ? `, plus ${c.partly} partly confirmed` : ""}`}>
              <span className="text-forest">
                <NumberFlow value={c.confirmed} />
              </span>
            </Stat>
            <Stat label="Real gap, wrong cause" note="the pattern is real, the explanation sales gives is not">
              <span className={c.wrongCause ? "text-cargo-ink" : undefined}>
                <NumberFlow value={c.wrongCause} />
              </span>
            </Stat>
            <Stat label="Cannot test with this export" note="the export lacks the fields">
              <NumberFlow value={c.cannot} />
            </Stat>
          </div>
        </div>

        <nav className="mt-9 flex flex-wrap gap-2" aria-label="Business pillars">
          {F.pillars.map((p, i) => (
            <button
              key={p.id}
              type="button"
              onClick={() => document.getElementById(`pillar-${p.id}`)?.scrollIntoView({ behavior: "smooth", block: "start" })}
              className="cursor-pointer rounded-[3px] border border-line bg-card px-3 py-1.5 text-[13px] text-ink-2 hover:border-line-strong hover:text-ink"
            >
              <span className="mr-1.5 font-mono text-[11px] text-ink-3">{String(i + 1).padStart(2, "0")}</span>
              {p.title}
            </button>
          ))}
        </nav>
      </section>

      <div className="space-y-14 pb-6">
        {F.pillars.map((p, i) => {
          const hs = F.hypotheses.filter((h) => h.pillar === p.id);
          const confirmed = hs.filter((h) => h.tone === "driver").length;
          const wrong = hs.filter((h) => h.tone === "myth").length;
          const cannot = hs.filter((h) => h.tone === "cannot").length;
          return (
            <section key={p.id} id={`pillar-${p.id}`} className="scroll-mt-32 border-t-2 border-navy pt-5" data-testid={`pillar-${p.id}`}>
              <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
                <div>
                  <div className="font-mono text-[11px] tracking-[0.08em] text-ink-3">PILLAR {String(i + 1).padStart(2, "0")}</div>
                  <h2 className="mt-1.5 font-serif text-[27px] leading-tight font-medium text-navy">{p.title}</h2>
                  <p className="mt-2 text-[14px] leading-6 text-ink-2">{p.blurb}</p>
                  <p className="mt-3 text-xs text-ink-3">
                    {hs.length} beliefs · {confirmed} confirmed{wrong ? ` · ${wrong} wrong cause` : ""}{cannot ? ` · ${cannot} cannot test` : ""}
                  </p>
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  {hs.map((h) => (
                    <BeliefCard key={h.id} h={h} mode={mode} onOpen={onOpen} />
                  ))}
                </div>
              </div>
            </section>
          );
        })}
      </div>
    </>
  );
}
