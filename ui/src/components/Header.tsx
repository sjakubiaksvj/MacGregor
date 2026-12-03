import type { View } from "@/components/CommandMenu";
import { IconAnchor, IconSearch } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const TABS: Array<{ id: View; label: string }> = [
  { id: "findings", label: "Overview" },
  { id: "explore", label: "Explore" },
  { id: "playbook", label: "What to do" },
  { id: "data", label: "How we checked the data" },
];

const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);

export function Header({ view, onView, onSearch }: { view: View; onView: (v: View) => void; onSearch: () => void }) {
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

      <nav className="flex items-center gap-1 overflow-x-auto border-t border-line bg-card px-5 py-1.5 lg:hidden" aria-label="Views (compact)">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => onView(t.id)}
            className={cn("shrink-0 cursor-pointer rounded-[3px] px-2.5 py-1.5 text-[13px]", view === t.id ? "bg-navy text-white" : "text-ink-3")}
          >
            {t.label}
          </button>
        ))}
      </nav>
    </header>
  );
}
