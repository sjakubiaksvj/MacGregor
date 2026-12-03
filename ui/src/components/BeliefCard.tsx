import { Comparison } from "@/components/Comparison";
import { IconArrow } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { VerdictChip } from "@/components/VerdictChip";
import { num } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Hypothesis, Mode } from "@/types";

const STRIPE: Record<string, string> = {
  driver: "bg-forest",
  myth: "bg-cargo",
  partial: "bg-steel",
  cannot: "bg-fog",
};

/** Footer: what one row of the comparison is, and who is left out, in plain words. */
function footerNote(h: Hypothesis, mode: Mode): string {
  const grain = h.chart[mode].grain === "line" ? "Counted per part line" : "Counted per quote";
  const timed = h.stats.timed_quotes as number | undefined;
  if ((h.id === "H3" || h.id === "H12") && timed) return `${grain} · ${num(timed)} quotes with a logged request date; the migration batch is left out`;
  return grain;
}

export function BeliefCard({ h, mode, onOpen }: { h: Hypothesis; mode: Mode; onOpen: (id: string) => void }) {
  const c = mode === "raw" ? h.raw : h.controlled;
  return (
    <Card id={`card-${h.id}`} className="relative flex flex-col overflow-hidden" data-testid={`card-${h.id}`}>
      <div className={cn("h-[3px] w-full transition-colors duration-300", mode === "raw" ? "bg-line-strong" : STRIPE[h.tone])} />
      <div className="flex flex-1 flex-col p-5">
        <div className="flex items-start justify-between gap-3">
          <VerdictChip h={h} mode={mode} />
          <span className="pt-0.5 font-mono text-[11px] tracking-wide text-ink-3">{h.ref}</span>
        </div>
        <h3 className="mt-3 text-[17px] leading-snug font-semibold text-ink">
          <button type="button" onClick={() => onOpen(h.id)} className="cursor-pointer text-left hover:text-steel">
            {h.business_title}
          </button>
        </h3>
        <p className="mt-1.5 font-serif text-[15.5px] leading-snug text-ink-2 italic">“{h.belief}”</p>

        <div className="mt-5 border-t border-line pt-4">
          <p className="mb-3 text-[11px] font-medium tracking-[0.06em] text-ink-3 uppercase">
            {mode === "raw" ? "What the pivot table shows" : c.adjusted ? "Like-for-like estimate" : "Fairer comparison"}
            <span className="ml-1.5 tracking-normal normal-case">· {c.title}</span>
          </p>
          <Comparison c={c} />
        </div>

        <p className={cn("mt-4 text-[14px] leading-relaxed", mode === "raw" ? "text-ink-3" : "text-ink")}>
          {mode === "raw" ? h.why_sales_believe : h.headline}
        </p>
      </div>
      <div className="flex items-center justify-between border-t border-line px-5 py-2.5">
        <span className="pr-3 text-xs text-ink-3">{footerNote(h, mode)}</span>
        <Button variant="ghost" size="sm" onClick={() => onOpen(h.id)} aria-label={`Open analysis: ${h.business_title}`}>
          Open analysis <IconArrow />
        </Button>
      </div>
    </Card>
  );
}
