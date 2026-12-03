import { BeliefCard } from "@/components/BeliefCard";
import { ToneIcon } from "@/components/icons";
import { Card } from "@/components/ui/card";
import { F, GROUPS, groupOf, HYP } from "@/data";
import { num, pct } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Hypothesis } from "@/types";

const TILE: Record<string, string> = {
  driver: "bg-forest text-white hover:bg-[#17573c]",
  partial: "bg-steel text-white hover:bg-[#234c6e]",
  myth: "bg-cargo text-white hover:bg-cargo-ink",
  cannot: "bg-fog-soft text-ink-2 border border-line-strong hover:bg-line",
};

const GROUP_INK: Record<string, string> = { true: "text-forest", "other-cause": "text-cargo-ink", cannot: "text-ink-2" };

/** The picture: all 16 beliefs as tiles, grouped by answer. Each tile opens its belief. */
function Scoreboard({ onOpen }: { onOpen: (id: string) => void }) {
  return (
    <div className="divide-y divide-line" data-testid="scoreboard">
      {GROUPS.map((g) => {
        const hs = F.hypotheses.filter((h) => groupOf(h).id === g.id);
        return (
          <div key={g.id} className="grid items-center gap-x-4 gap-y-2 py-3 first:pt-0 last:pb-0 sm:grid-cols-[150px_minmax(0,1fr)]">
            <div className="flex items-baseline gap-2">
              <span className={cn("w-[1.3em] text-[36px] leading-none font-semibold", GROUP_INK[g.id])}>{hs.length}</span>
              <span className="text-[14px] leading-tight text-ink-2">{g.short}</span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {hs.map((h) => (
                <button
                  key={h.id}
                  type="button"
                  onClick={() => onOpen(h.id)}
                  title={h.card.question}
                  aria-label={`${h.card.question} ${h.verdict}`}
                  className={cn("flex h-11 w-11 cursor-pointer items-center justify-center rounded-[3px] font-mono text-[12px] font-medium transition-colors", TILE[h.tone])}
                >
                  {h.id}
                </button>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function FirstActions({ onPlaybook }: { onPlaybook: () => void }) {
  return (
    <section className="mt-12" aria-labelledby="first-actions">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="first-actions" className="font-serif text-[28px] leading-tight font-medium text-navy">
          Start with these three
        </h2>
        <button type="button" onClick={onPlaybook} className="cursor-pointer text-[14px] font-medium text-steel hover:underline">
          All six actions →
        </button>
      </div>
      <ol className="mt-4 grid gap-4 md:grid-cols-3">
        {F.playbook.slice(0, 3).map((l) => (
          <li key={l.rank}>
            <Card className="flex h-full flex-col p-5">
              <div className="flex items-center gap-3">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-navy text-[14px] font-semibold text-white">{l.rank}</span>
                <h3 className="text-[17px] leading-snug font-semibold text-ink">{l.lever}</h3>
              </div>
              <p className="mt-3 flex-1 text-[14.5px] leading-6 text-ink">{l.do}</p>
              <p className="mt-3 border-t border-line pt-3 text-[13px] leading-5 text-ink-3">{l.evidence}</p>
            </Card>
          </li>
        ))}
      </ol>
    </section>
  );
}

function Group({ g, onOpen }: { g: (typeof GROUPS)[number]; onOpen: (id: string) => void }) {
  const hs: Hypothesis[] = F.hypotheses.filter((h) => groupOf(h).id === g.id);
  const tone = g.id === "true" ? "driver" : g.id === "other-cause" ? "myth" : "cannot";
  return (
    <section id={`group-${g.id}`} className="scroll-mt-24 pt-12" data-testid={`group-${g.id}`}>
      <div className="flex items-start gap-3">
        <ToneIcon tone={tone} width={22} height={22} className={cn("mt-1 shrink-0", GROUP_INK[g.id])} />
        <div>
          <h2 className="font-serif text-[28px] leading-tight font-medium text-navy">
            {g.title} <span className="text-ink-3">({hs.length})</span>
          </h2>
          <p className="mt-1 max-w-[68ch] text-[15px] leading-6 text-ink-2">{g.blurb}</p>
        </div>
      </div>
      <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {hs.map((h) => (
          <BeliefCard key={h.id} h={h} onOpen={onOpen} />
        ))}
      </div>
    </section>
  );
}

export function Findings({ onOpen, onPlaybook, onExplore }: { onOpen: (id: string) => void; onPlaybook: () => void; onExplore: () => void }) {
  const m = F.meta;
  const s16 = HYP.H16.stats as Record<string, number>;
  return (
    <>
      <section className="pt-10 sm:pt-12">
        <div className="grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:items-end">
          <div>
            <h1 className="font-serif text-[40px] leading-[1.05] font-medium text-balance text-navy sm:text-[50px]">{m.title}</h1>
            <p className="mt-4 max-w-[46ch] text-[17px] leading-7 text-ink-2">
              We checked {m.n_hypotheses} things sales often say about lost quotes against {num(m.decided_quotes)} quotes that were won or lost. Open any
              square or card to see why.
            </p>
            <p className="mt-5 flex items-baseline gap-3">
              <span className="text-[44px] leading-none font-semibold text-navy" data-testid="win-rate">
                {pct(m.baseline_win_rate)}
              </span>
              <span className="text-[14px] leading-snug text-ink-3">
                of quotes are won
                <br />
                {num(m.won_quotes)} of {num(m.decided_quotes)}, not counting {num(s16.abandoned)} with no decision
              </span>
            </p>
          </div>
          <Card className="p-5 sm:p-6">
            <Scoreboard onOpen={onOpen} />
          </Card>
        </div>
        <button
          type="button"
          onClick={onExplore}
          data-testid="explore-cta"
          className="mt-6 flex w-full cursor-pointer items-center justify-between gap-4 rounded-[3px] border border-navy bg-navy px-5 py-4 text-left text-white hover:bg-[#13304c]"
        >
          <span>
            <span className="block text-[16px] font-semibold">See it for your own office, product line or customers</span>
            <span className="block text-[13.5px] text-white/75">Interactive: click a bar to filter, or type “compressors in the Americas 2025”.</span>
          </span>
          <span className="shrink-0 text-[14px] font-medium">Explore →</span>
        </button>
      </section>

      <FirstActions onPlaybook={onPlaybook} />

      {GROUPS.map((g) => (
        <Group key={g.id} g={g} onOpen={onOpen} />
      ))}

      <details className="mt-12 rounded-[3px] border border-line bg-card p-5">
        <summary className="cursor-pointer text-[15px] font-medium text-steel select-none">Read the whole summary in words</summary>
        <p className="mt-3 max-w-[75ch] text-[15.5px] leading-7 text-ink" data-testid="executive-summary">
          {F.executive_summary}
        </p>
        <p className="mt-3 max-w-[75ch] text-[14px] leading-6 text-ink-3">
          How to read the answers: a simple pivot table can make a factor look guilty when something else is behind it (big quotes, for example, also
          have many lines). Each belief is therefore also checked by comparing quotes that are alike in price, size, product line, account and office.
          Both views are inside every card.
        </p>
      </details>
    </>
  );
}
