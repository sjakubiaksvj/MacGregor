import { Badge } from "@/components/ui/badge";
import { ToneIcon } from "@/components/icons";
import type { Hypothesis, Mode } from "@/types";

/** Raw view shows what a pivot table suggests; controlled view shows the tested verdict. */
export function VerdictChip({ h, mode, className }: { h: Hypothesis; mode: Mode; className?: string }) {
  if (mode === "raw") {
    const cannot = h.raw_verdict === "Cannot test";
    return (
      <Badge tone={cannot ? "cannot" : "raw"} className={className}>
        <ToneIcon tone={cannot ? "cannot" : "raw"} />
        Pivot says: {h.raw_verdict.toLowerCase()}
      </Badge>
    );
  }
  return (
    <Badge tone={h.tone} className={className}>
      <ToneIcon tone={h.tone} />
      {h.verdict}
    </Badge>
  );
}
