import NumberFlow from "@number-flow/react";
import type { View } from "@/components/CommandMenu";
import { IconAnchor, IconSearch } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { F, MODE_LABEL, PIVOT_TRUE, verdictCounts } from "@/data";
import { cn } from "@/lib/utils";
import type { Mode } from "@/types";

const TABS: Array<{ id: View; label: string }> = [
  { id: "findings", label: "Findings" },
  { id: "playbook", label: "Action Playbook" },
  { id: "data", label: "Data Trust & Hygiene" },
];

const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);

export function Header({
  view,
  mode,
  onView,
  onMode,
  onSearch,
}: {
  view: View;
  mode: Mode;
  onView: (v: View) => void;
  onMode: (m: Mode) => void;
  onSearch: () => void;
}) {
  const c = verdictCounts();
  const n = F.meta.n_hypotheses;
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-canvas">
      <div className="mx-auto flex h-14 max-w-[1240px] items-center gap-6 px-5 sm:px-8">
        <button type="button" onClick={() => onView("findings")} className="flex shrink-0 cursor-pointer items-center gap-2.5 text-navy">
          <IconAnchor width={20} height={20} />
          <span className="font-serif text-[19px] leading-none font-medium">Quote Audit</span>
          <span className="hidden font-mono text-[10.5px] tracking-[0.08em] text-ink-3 uppercase md:inline">GSD spare parts · win/loss</span>
        </button>
        <nav className="ml-2 hidden items-center gap-1 lg:flex" aria-label="Views">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => onView(t.id)}
              aria-current={view === t.id ? "page" : undefined}
              className={cn(
                "relative h-14 cursor-pointer px-3 text-[13.5px] font-medium transition-colors",
                view === t.id ? "text-navy" : "text-ink-3 hover:text-ink",
              )}
            >
              {t.label}
              {view === t.id && <span className="absolute inset-x-3 bottom-0 h-[2px] bg-navy" />}
            </button>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={onSearch} aria-label="Search (Ctrl+K)" data-testid="open-search">
            <IconSearch />
            <span className="hidden sm:inline">Search</span>
            <kbd className="ml-1 hidden rounded-[2px] border border-line px-1 font-mono text-[10.5px] text-ink-3 sm:inline">
              {isMac ? "⌘K" : "Ctrl K"}
            </kbd>
          </Button>
        </div>
      </div>

      {/* Signature control: the same 16 beliefs, seen through a pivot table vs. through the controlled models. */}
      <div className="border-t border-line bg-card">
        <div className="mx-auto flex max-w-[1240px] flex-wrap items-center gap-x-6 gap-y-2 px-5 py-2 sm:px-8">
          <div className="flex items-center gap-3" role="group" aria-label="Reality switch">
            <button
              type="button"
              onClick={() => onMode("raw")}
              className={cn("cursor-pointer text-[13.5px] transition-colors", mode === "raw" ? "font-semibold text-ink" : "text-ink-3 hover:text-ink")}
            >
              {MODE_LABEL.raw}
            </button>
            <Switch
              checked={mode === "controlled"}
              onCheckedChange={(on) => onMode(on ? "controlled" : "raw")}
              aria-label="Show the like-for-like comparison"
              data-testid="reality-switch"
            />
            <button
              type="button"
              onClick={() => onMode("controlled")}
              className={cn("cursor-pointer text-[13.5px] transition-colors", mode === "controlled" ? "font-semibold text-ink" : "text-ink-3 hover:text-ink")}
            >
              {MODE_LABEL.controlled}
            </button>
          </div>
          <div className="flex items-center gap-4 text-[12.5px] text-ink-2" aria-live="polite" data-testid="reality-counts">
            {mode === "raw" ? (
              <span className="inline-flex items-baseline gap-1">
                <span className="text-ink-3">Pivot says true</span>
                <NumberFlow value={PIVOT_TRUE} className="font-semibold text-ink" />
                <span className="text-ink-3">/ {n}</span>
              </span>
            ) : (
              <>
                <span className="inline-flex items-baseline gap-1">
                  <span className="text-ink-3">Confirmed</span>
                  <NumberFlow value={c.confirmed} className="font-semibold text-forest" />
                  <span className="text-ink-3">/ {n}</span>
                </span>
                <span className="inline-flex items-baseline gap-1">
                  <span className="text-ink-3">Partly</span>
                  <NumberFlow value={c.partly} className="font-semibold text-ink" />
                </span>
                <span className="inline-flex items-baseline gap-1">
                  <span className="text-ink-3">Wrong cause</span>
                  <NumberFlow value={c.wrongCause} className={cn("font-semibold", c.wrongCause ? "text-cargo-ink" : "text-ink")} />
                </span>
                <span className="inline-flex items-baseline gap-1">
                  <span className="text-ink-3">Cannot test</span>
                  <NumberFlow value={c.cannot} className="font-semibold text-ink" />
                </span>
              </>
            )}
          </div>
          <nav className="flex items-center gap-1 lg:hidden" aria-label="Views (compact)">
            {TABS.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => onView(t.id)}
                className={cn("cursor-pointer rounded-[3px] px-2 py-1 text-xs", view === t.id ? "bg-navy text-white" : "text-ink-3")}
              >
                {t.label}
              </button>
            ))}
          </nav>
        </div>
      </div>
    </header>
  );
}
