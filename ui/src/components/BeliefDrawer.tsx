import { useEffect, useState } from "react";
import { Drawer } from "vaul";
import { CardBars, MissingNote } from "@/components/BeliefCard";
import { Comparison } from "@/components/Comparison";
import { IconClose } from "@/components/icons";
import { BreakdownTables, StatsPanel } from "@/components/StatsPanel";
import { Button } from "@/components/ui/button";
import { VerdictChip } from "@/components/VerdictChip";
import { ChartTable, unitCaption, WinRateChart } from "@/components/WinRateChart";
import { HYP, PILLAR_TITLE } from "@/data";
import { RefText } from "@/lib/refs";
import { cn } from "@/lib/utils";
import type { Hypothesis, Mode } from "@/types";

function Section({ title, children, className }: { title: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={cn("border-t border-line pt-5", className)}>
      <h3 className="mb-3 text-[15px] font-semibold text-ink">{title}</h3>
      {children}
    </section>
  );
}

function ChartPanel({ h, view }: { h: Hypothesis; view: Mode }) {
  const chart = h.chart[view];
  const cmp = view === "raw" ? h.raw : h.controlled;
  return (
    <div className="rounded-xl border border-line bg-card" data-testid={`chart-${view}`}>
      <div className="p-4">
        <p className="mb-1 text-[13px] font-medium text-ink-3">{view === "raw" ? "At first sight (a simple pivot table)" : "Comparing like with like"}</p>
        <h4 className="text-[15px] leading-snug font-semibold text-ink">{chart.title}</h4>
        <p className="mb-3 text-xs text-ink-3">{unitCaption(chart)}</p>
        <WinRateChart chart={chart} />
        <div className="mt-4 border-t border-line pt-3">
          <p className="mb-2 text-xs text-ink-3">{cmp.title}</p>
          <Comparison c={cmp} />
        </div>
        <details className="group mt-3">
          <summary className="cursor-pointer text-xs font-medium text-steel select-none hover:underline">Show as table</summary>
          <div className="mt-2">
            <ChartTable chart={chart} />
          </div>
        </details>
      </div>
    </div>
  );
}

export function BeliefDrawer({ id, onClose, onOpen }: { id: string | null; onClose: () => void; onOpen: (id: string) => void }) {
  // Keep the last belief rendered while the drawer animates closed.
  const [shown, setShown] = useState<Hypothesis | null>(id ? HYP[id] : null);
  useEffect(() => {
    if (id && HYP[id]) setShown(HYP[id]);
  }, [id]);
  const h = (id && HYP[id]) || shown;
  const open = Boolean(id && HYP[id]);

  return (
    <Drawer.Root open={open} onOpenChange={(o) => !o && onClose()} direction="right">
      <Drawer.Portal>
        <Drawer.Overlay className="fixed inset-0 z-40 bg-black/60" />
        <Drawer.Content
          className="fixed top-0 right-0 bottom-0 z-50 flex w-[min(940px,100vw)] flex-col border-l border-line bg-canvas outline-none"
          data-testid="belief-drawer"
        >
          {h && (
            <>
              <div className="flex items-center justify-between gap-4 border-b border-line bg-card px-6 py-3">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="font-mono text-[11px] tracking-wide text-ink-3">{h.ref}</span>
                  <span className="truncate text-xs text-ink-3">{PILLAR_TITLE[h.pillar]}</span>
                </div>
                <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close analysis">
                  <IconClose />
                </Button>
              </div>
              <div className="flex-1 overflow-y-auto px-6 pt-6 pb-16" data-vaul-no-drag>
                <div className="mx-auto max-w-[860px] space-y-7">
                  <header>
                    <p className="text-[13px] text-ink-3">{h.card.short}</p>
                    <Drawer.Title className="mt-1 font-serif text-[30px] leading-tight font-medium text-balance text-navy">{h.card.question}</Drawer.Title>
                    <Drawer.Description className="mt-2 text-[15px] leading-snug text-ink-2">
                      As sales put it: “{h.belief}”. {h.why_sales_believe}
                    </Drawer.Description>
                    <div className="mt-4">
                      <VerdictChip h={h} mode="controlled" />
                    </div>
                  </header>

                  <div className="rounded-xl border border-line bg-card p-5">
                    <p className="text-[17px] leading-snug font-semibold text-ink">{h.headline}</p>
                    <p className="mt-2 text-[15px] leading-7 text-ink-2">{h.narrative}</p>
                    <p className="mt-3 font-mono text-[10.5px] text-ink-3">
                      {h.narrative_source === "claude-cache"
                        ? "Text drafted by AI (Claude). Every number in it was checked automatically against the analysis."
                        : "Text generated from the analysis by fixed templates."}
                    </p>
                  </div>

                  <div className="rounded-xl border border-navy/25 bg-steel-soft p-5" data-testid="drawer-action">
                    <p className="text-[13px] font-medium text-steel">What to do</p>
                    <p className="mt-1 text-[16px] leading-7 text-ink">
                      <RefText text={h.action} onOpen={onOpen} />
                    </p>
                  </div>

                  {h.card.missing ? <MissingNote text={h.card.missing} /> : <CardBars h={h} className="rounded-xl border border-line bg-card p-5" />}

                  <Section title="The numbers behind it">
                    <div className="grid gap-4 lg:grid-cols-2">
                      <ChartPanel h={h} view="raw" />
                      <ChartPanel h={h} view="controlled" />
                    </div>
                  </Section>

                  <Section title="What the data cannot say">
                    <ul className="space-y-2 text-[14px] leading-6 text-ink-2">
                      {h.cannot_say.map((c) => (
                        <li key={c} className="flex gap-2.5">
                          <span className="mt-[9px] h-[5px] w-[5px] shrink-0 bg-fog" aria-hidden="true" />
                          <span>{c}</span>
                        </li>
                      ))}
                    </ul>
                  </Section>

                  <details className="border-t border-line pt-5" data-testid="breakdown-details">
                    <summary className="cursor-pointer text-[14px] font-medium text-steel select-none hover:underline">
                      Does it hold in every product line and office?
                    </summary>
                    <div className="mt-4">
                      <BreakdownTables bd={h.breakdowns} />
                    </div>
                  </details>

                  <details className="group border-t border-line pt-5" data-testid="analyst-details">
                    <summary className="cursor-pointer text-[14px] font-medium text-steel select-none hover:underline">
                      For analysts: how it was tested, and every statistic
                    </summary>
                    <dl className="mt-4 grid gap-3 text-[14px] leading-6">
                      <div>
                        <dt className="text-xs text-ink-3">Why sales believe it</dt>
                        <dd className="text-ink-2">{h.why_sales_believe}</dd>
                      </div>
                      <div>
                        <dt className="text-xs text-ink-3">Testable claim</dt>
                        <dd className="text-ink-2">{h.claim}</dd>
                      </div>
                      <div>
                        <dt className="text-xs text-ink-3">Grain</dt>
                        <dd className="text-ink-2">
                          <span className="font-mono text-[12.5px] text-ink">{h.grain}</span>. {h.grain_reason}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-xs text-ink-3">Population</dt>
                        <dd className="text-ink-2">{h.population}</dd>
                      </div>
                      {h.controlled.method && (
                        <div>
                          <dt className="text-xs text-ink-3">Like-for-like method</dt>
                          <dd className="text-ink-2">{h.controlled.method}</dd>
                        </div>
                      )}
                    </dl>
                    <div className="mt-5">
                      <StatsPanel stats={h.stats} />
                    </div>
                  </details>
                </div>
              </div>
            </>
          )}
        </Drawer.Content>
      </Drawer.Portal>
    </Drawer.Root>
  );
}
