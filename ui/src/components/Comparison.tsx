import NumberFlow from "@number-flow/react";
import { cn } from "@/lib/utils";
import { num, patternLabel, pLabel, pp } from "@/lib/format";
import type { Comparison as Cmp, Side } from "@/types";

/** Rounded to one decimal before animating, so the card shows exactly what the text says (no banker's-rounding drift). */
const ONE_DP = { minimumFractionDigits: 1, maximumFractionDigits: 1 } as const;

function scaleMax(c: Cmp) {
  const m = Math.max(c.a.win_rate ?? 0, c.b.win_rate ?? 0, 0.5);
  return Math.min(1, Math.ceil(m * 10) / 10);
}

function Row({ side, max, strong }: { side: Side; max: number; strong: boolean }) {
  const v = side.win_rate;
  return (
    <div className="grid grid-cols-[1fr_auto] items-end gap-x-3 gap-y-1">
      <div className="min-w-0 text-[13px] leading-snug text-ink-2">
        <span className="line-clamp-2">{side.label}</span>
      </div>
      <div className={cn("text-right text-[20px] leading-none font-semibold text-ink", !strong && "text-ink-2")}>
        {v === null || v === undefined ? "—" : <NumberFlow value={Number((v * 100).toFixed(1))} format={ONE_DP} suffix="%" locales="en-US" />}
      </div>
      <div className="col-span-2 flex items-center gap-2">
        <div className="relative h-[6px] flex-1 bg-wash" aria-hidden="true">
          <div
            className={cn("absolute inset-y-0 left-0 rounded-r-[2px] transition-[width] duration-500 ease-out", strong ? "bg-steel-chart" : "bg-[#9db4cc]")}
            style={{ width: `${Math.max(0, Math.min(1, (v ?? 0) / max)) * 100}%` }}
          />
        </div>
        <span className="w-[86px] shrink-0 text-right font-mono text-[11px] text-ink-3">
          {side.n ? `n = ${num(side.n)}` : ""}
        </span>
      </div>
    </div>
  );
}

/** Two-row comparison used on cards; NumberFlow animates the values when the reality switch flips. */
export function Comparison({ c, className }: { c: Cmp; className?: string }) {
  const max = scaleMax(c);
  const p = c.p_value ?? c.p_value_model ?? c.p_value_test ?? c.p_value_interaction ?? null;
  const aHigher = (c.a.win_rate ?? 0) >= (c.b.win_rate ?? 0);
  return (
    <div className={cn("space-y-3", className)}>
      <Row side={c.a} max={max} strong={aHigher} />
      <Row side={c.b} max={max} strong={!aHigher} />
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[11px] text-ink-3">
        {c.gap_pp !== null && c.gap_pp !== undefined && <span>Difference {pp(c.gap_pp)}</span>}
        {p !== null && (
          <span title={pLabel(p)} className={p < 0.05 ? "text-ink-2" : undefined}>
            {patternLabel(p)}
          </span>
        )}
        {c.adjusted && (
          <span className="text-steel">
            Like-for-like estimate{c.model_n ? ` from ${num(c.model_n)} quotes` : ""}
          </span>
        )}
      </div>
    </div>
  );
}
