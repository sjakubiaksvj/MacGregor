import { useCallback, useEffect, useState } from "react";
import { BeliefDrawer } from "@/components/BeliefDrawer";
import { CommandMenu, type View } from "@/components/CommandMenu";
import { Header } from "@/components/Header";
import { F, HYP } from "@/data";
import { DataTrust } from "@/views/DataTrust";
import { Explore } from "@/views/Explore";
import { Findings } from "@/views/Findings";
import { Playbook } from "@/views/Playbook";

// Routing is useState + location.hash only: no History API, which Safari blocks on file://.
// Hashes are plain names (#playbook, #findings-H5) so they also survive inside a Claude artifact.
const VIEWS: View[] = ["findings", "explore", "playbook", "data"];

function parseHash(): { view: View; open: string | null } {
  const parts = window.location.hash.replace(/^#\/?/, "").split(/[-/]/).filter(Boolean);
  if (parts.length === 1 && HYP[parts[0]]) return { view: "findings", open: parts[0] };
  const view = (VIEWS as string[]).includes(parts[0] ?? "") ? (parts[0] as View) : "findings";
  const open = parts[1] && HYP[parts[1]] ? parts[1] : null;
  return { view, open };
}

function setHash(view: View, open: string | null) {
  const next = `#${view}${open ? `-${open}` : ""}`;
  if (window.location.hash !== next) window.location.hash = next;
}

export default function App() {
  const [route, setRoute] = useState(parseHash);
  const [searchOpen, setSearchOpen] = useState(false);

  useEffect(() => {
    const onHash = () => setRoute(parseHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const goView = useCallback((v: View) => {
    setHash(v, null);
    window.scrollTo({ top: 0 });
  }, []);
  const openBelief = useCallback((id: string) => setHash(route.view, id), [route.view]);
  const closeBelief = useCallback(() => setHash(route.view, null), [route.view]);

  const goGroup = useCallback((groupId: string) => {
    setHash("findings", null);
    window.setTimeout(() => document.getElementById(`group-${groupId}`)?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
  }, []);

  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:bg-card focus:px-3 focus:py-2">
        Skip to content
      </a>
      <Header view={route.view} onView={goView} onSearch={() => setSearchOpen(true)} />
      <main id="main" className="mx-auto max-w-[1240px] px-5 sm:px-8">
        {route.view === "findings" && <Findings onOpen={openBelief} onPlaybook={() => goView("playbook")} onExplore={() => goView("explore")} />}
        {route.view === "explore" && <Explore onOpen={openBelief} />}
        {route.view === "playbook" && <Playbook onOpen={openBelief} />}
        {route.view === "data" && <DataTrust />}
      </main>
      <footer className="mt-16 border-t border-line">
        <div className="mx-auto flex max-w-[1240px] flex-col gap-2 px-5 py-6 text-xs text-ink-3 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <span>
            {F.meta.data_note} Generated {F.meta.generated_at}.
          </span>
          <span className="font-mono">facts {F.meta.facts_hash}</span>
        </div>
      </footer>

      <BeliefDrawer id={route.open} onClose={closeBelief} />
      <CommandMenu
        open={searchOpen}
        onOpenChange={setSearchOpen}
        onBelief={openBelief}
        onView={goView}
        onGroup={goGroup}
      />
    </div>
  );
}
