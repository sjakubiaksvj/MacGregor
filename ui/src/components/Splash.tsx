import { useEffect, useState } from "react";
import { IconAnchor } from "@/components/icons";

const reduceMotion = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/**
 * The opening moment when the page (or the installed desktop app) starts: the white anchor tile drops in,
 * the name follows, a thin gradient line draws, then everything fades into the page. About 1.8 s; skipped
 * with reduced motion. It only covers the page, so the page is already loaded underneath.
 */
export function Splash() {
  const [phase, setPhase] = useState<"in" | "out" | "gone">(() => (reduceMotion() ? "gone" : "in"));
  useEffect(() => {
    if (phase === "gone") return;
    const t1 = window.setTimeout(() => setPhase("out"), 1500);
    const t2 = window.setTimeout(() => setPhase("gone"), 2050);
    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  if (phase === "gone") return null;
  return (
    <div
      className={`splash fixed inset-0 z-[100] flex flex-col items-center justify-center bg-canvas ${phase === "out" ? "splash-out" : ""}`}
      data-testid="splash"
      aria-hidden="true"
      onClick={() => setPhase("gone")}
    >
      <span className="splash-tile flex h-24 w-24 items-center justify-center rounded-[28px] bg-white">
        <IconAnchor width={60} height={60} className="text-[#0c2338]" strokeWidth={2.2} />
      </span>
      <span className="splash-name mt-6 text-[34px] leading-none font-extrabold tracking-tight text-navy">Quote Audit</span>
      <span className="splash-line bg-grad mt-5 h-[3px] w-40 rounded-full" />
      <span className="splash-sub mt-4 text-[14px] text-ink-3">Why do we win or lose quotes?</span>
    </div>
  );
}
