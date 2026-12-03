import { IconArrow } from "@/components/icons";
import { Card } from "@/components/ui/card";
import { VerdictChip } from "@/components/VerdictChip";
import { cn } from "@/lib/utils";
import type { CardRow, CardView, Hypothesis } from "@/types";

const UNIT_NOTE: Record<CardView["unit"], string> = {
  quote: "won",
  line: "ordered",
  share: "",
};

/** One labelled bar: label left, big figure right, bar underneath. Plain HTML so it never overlaps at any width. */
function Bar({ row, max, strong, unit }: { row: CardRow; max: number; strong: boolean; unit: CardView["unit"] }) {
  const v = row.rate ?? 0;
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-3">
      <span className="text-[14px] leading-snug text-ink-2">{row.label}</span>
      <span className={cn("text-[22px] leading-none font-semibold whitespace-nowrap", strong ? "text-ink" : "text-ink-2")}>
        {row.rate === null ? "—" : `${(v * 100).toFixed(1)}%`}
        {UNIT_NOTE[unit] && <span className="ml-1 text-[12px] font-normal text-ink-3">{UNIT_NOTE[unit]}</span>}
      </span>
      <div className="col-span-2 mt-1.5 h-2 bg-wash" aria-hidden="true">
        <div
          className={cn("h-full rounded-r-[2px]", strong ? "bg-steel-chart" : "bg-[#9db4cc]")}
          style={{ width: `${Math.max(0, Math.min(1, v / max)) * 100}%` }}
        />
      </div>
    </div>
  );
}

function ViewBlock({ view, max }: { view: CardView; max: number }) {
  const top = Math.max(...view.rows.map((r) => r.rate ?? 0));
  return (
    <div>
      <p className="mb-2 text-[13px] text-ink-3">{view.title}</p>
      <div className="space-y-3">
        {view.rows.map((r) => (
          <Bar key={r.label} row={r} max={max} strong={(r.rate ?? 0) === top} unit={view.unit} />
        ))}
      </div>
    </div>
  );
}

/** The bars of a belief card, on one shared scale so two views can be compared at a glance. */
export function CardBars({ h, className }: { h: Hypothesis; className?: string }) {
  const rates = h.card.views.flatMap((v) => v.rows.map((r) => r.rate ?? 0));
  const max = Math.min(1, Math.max(0.5, ...rates));
  return (
    <div className={cn("space-y-5", className)}>
      {h.card.views.map((v) => (
        <ViewBlock key={v.title} view={v} max={max} />
      ))}
    </div>
  );
}

export function MissingNote({ text }: { text: string }) {
  return (
    <div className="rounded-[3px] border border-dashed border-line-strong bg-canvas px-4 py-3">
      <p className="text-[13px] text-ink-3">Missing from the data</p>
      <p className="mt-0.5 text-[14px] leading-snug text-ink-2">{text}</p>
    </div>
  );
}

export function BeliefCard({ h, onOpen }: { h: Hypothesis; onOpen: (id: string) => void }) {
  return (
    <Card id={`card-${h.id}`} className="flex flex-col" data-testid={`card-${h.id}`}>
      <div className="flex flex-1 flex-col p-5">
        <div className="flex items-start justify-between gap-3">
          <VerdictChip h={h} mode="controlled" />
          <span className="pt-0.5 font-mono text-[11px] text-ink-3">{h.ref}</span>
        </div>
        <h3 className="mt-3 text-[18px] leading-snug font-semibold text-ink">
          <button type="button" onClick={() => onOpen(h.id)} className="cursor-pointer text-left hover:text-steel">
            {h.card.question}
          </button>
        </h3>

        <div className="mt-4 flex-1">{h.card.missing ? <MissingNote text={h.card.missing} /> : <CardBars h={h} />}</div>

        <p className="mt-4 text-[14.5px] leading-relaxed text-ink">{h.headline}</p>
      </div>
      <div className="flex items-center justify-between gap-3 border-t border-line px-5 py-2.5">
        <span className="min-w-0 truncate text-xs text-ink-3">{h.business_title}</span>
        <button
          type="button"
          onClick={() => onOpen(h.id)}
          aria-label={`Open analysis: ${h.business_title}`}
          className="inline-flex min-h-[36px] cursor-pointer items-center gap-1.5 text-[13.5px] font-medium text-steel hover:underline"
        >
          See why <IconArrow />
        </button>
      </div>
    </Card>
  );
}
