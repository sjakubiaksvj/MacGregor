import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { BeliefDrawer } from "@/components/BeliefDrawer";
import { CommandMenu, type View } from "@/components/CommandMenu";
import { Header } from "@/components/Header";
import { F, FLIPPED, HYP } from "@/data";
import type { Mode } from "@/types";
import { DataTrust } from "@/views/DataTrust";
import { Findings } from "@/views/Findings";
import { Playbook } from "@/views/Playbook";

// Routing is useState + location.hash only: no History API, which Safari blocks on file://.
const VIEWS: View[] = ["findings", "playbook", "data"];

function parseHash(): { view: View; open: string | null } {
  const parts = window.location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  if (parts.length === 1 && HYP[parts[0]]) return { view: "findings", open: parts[0] };
  const view = (VIEWS as string[]).includes(parts[0] ?? "") ? (parts[0] as View) : "findings";
  const open = parts[1] && HYP[parts[1]] ? parts[1] : null;
  return { view, open };
}

function setHash(view: View, open: string | null) {
  const next = `#/${view}${open ? `/${open}` : ""}`;
  if (window.location.hash !== next) window.location.hash = next;
}

export default function App() {
  const [route, setRoute] = useState(parseHash);
  const [mode, setMode] = useState<Mode>("controlled");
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

  const changeMode = useCallback(
    (m: Mode) => {
      if (m === mode) return;
      setMode(m);
      if (m === "controlled") {
        toast("Like-for-like comparison", {
          description: `${FLIPPED.length} beliefs show a real gap with the wrong explanation once similar quotes are compared: ${FLIPPED.map((id) => HYP[id].business_title).join(", ")}.`,
        });
      } else {
        toast("Simple pivot", { description: "What a simple pivot table of the export shows, before comparing like with like." });
      }
    },
    [mode],
  );

  const goPillar = useCallback(
    (pillarId: string) => {
      setHash("findings", null);
      window.setTimeout(() => document.getElementById(`pillar-${pillarId}`)?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
    },
    [],
  );

  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:bg-card focus:px-3 focus:py-2">
        Skip to content
      </a>
      <Header view={route.view} mode={mode} onView={goView} onMode={changeMode} onSearch={() => setSearchOpen(true)} />
      <main id="main" className="mx-auto max-w-[1240px] px-5 sm:px-8">
        {route.view === "findings" && <Findings mode={mode} onOpen={openBelief} onMode={changeMode} />}
        {route.view === "playbook" && <Playbook onOpen={openBelief} />}
        {route.view === "data" && <DataTrust />}
      </main>
      <footer className="mt-16 border-t border-line">
        <div className="mx-auto flex max-w-[1240px] flex-col gap-2 px-5 py-6 text-xs text-ink-3 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <span>
            {F.meta.data_note} Generated {F.meta.generated_at} from outputs/findings.json.
          </span>
          <span className="font-mono">facts {F.meta.facts_hash}</span>
        </div>
      </footer>

      <BeliefDrawer id={route.open} mode={mode} onClose={closeBelief} />
      <CommandMenu
        open={searchOpen}
        onOpenChange={setSearchOpen}
        mode={mode}
        onBelief={openBelief}
        onView={goView}
        onPillar={goPillar}
        onToggleMode={() => changeMode(mode === "raw" ? "controlled" : "raw")}
      />
    </div>
  );
}
