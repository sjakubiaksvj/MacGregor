import { ToneIcon } from "@/components/icons";
import { Card } from "@/components/ui/card";
import { F, HYP } from "@/data";

function RefButton({ id, onOpen }: { id: string; onOpen: (id: string) => void }) {
  const h = HYP[id];
  return (
    <button
      type="button"
      onClick={() => onOpen(id)}
      className="inline-flex cursor-pointer items-center gap-1.5 rounded-[3px] border border-line bg-card px-2 py-1 text-xs text-ink-2 hover:border-line-strong hover:text-ink"
    >
      <ToneIcon tone={h.tone} className={h.tone === "driver" ? "text-forest" : h.tone === "myth" ? "text-cargo" : "text-fog"} width={12} height={12} />
      {h.business_title}
      <span className="font-mono text-[10.5px] text-ink-3">{h.ref}</span>
    </button>
  );
}

export function Playbook({ onOpen }: { onOpen: (id: string) => void }) {
  const wrongCause = F.hypotheses.filter((h) => h.tone === "myth");
  return (
    <div className="pt-10 pb-6 sm:pt-14">
      <p className="font-mono text-[11px] tracking-[0.08em] text-ink-3 uppercase">For regional sales managers</p>
      <h1 className="mt-3 font-serif text-[40px] leading-[1.05] font-medium text-navy sm:text-[48px]">Sales Manager Action Playbook</h1>
      <p className="mt-3 max-w-[64ch] text-[16px] leading-7 text-ink-2">
        Six actions, ranked by how large and how clear the pattern behind them is. Each one is a habit a sales office can change without new systems,
        except the last, which fixes the data the next audit will need. They come from patterns in past quotes, so treat the first ones as trials and
        check the win rate after a quarter.
      </p>

      <ol className="mt-10 space-y-4" data-testid="playbook">
        {F.playbook.map((l) => (
          <li key={l.rank}>
            <Card className="grid gap-5 p-6 md:grid-cols-[72px_1fr_260px]">
              <div className="font-mono text-[34px] leading-none font-medium text-steel">{String(l.rank).padStart(2, "0")}</div>
              <div>
                <h2 className="font-serif text-[23px] leading-snug font-medium text-navy">{l.lever}</h2>
                <p className="mt-2 text-[15.5px] leading-7 text-ink">{l.do}</p>
                <div className="mt-4 flex flex-wrap gap-1.5">
                  {l.refs.map((r) => (
                    <RefButton key={r} id={r} onOpen={onOpen} />
                  ))}
                </div>
              </div>
              <div className="space-y-3 border-line text-[13.5px] leading-6 md:border-l md:pl-5">
                <div>
                  <div className="font-mono text-[10.5px] tracking-[0.08em] text-ink-3 uppercase">Evidence</div>
                  <div className="text-ink-2">{l.evidence}</div>
                </div>
                <div>
                  <div className="font-mono text-[10.5px] tracking-[0.08em] text-ink-3 uppercase">Owner</div>
                  <div className="text-ink">{l.owner}</div>
                </div>
              </div>
            </Card>
          </li>
        ))}
      </ol>

      <section className="mt-14 border-t-2 border-navy pt-5">
        <h2 className="font-serif text-[27px] font-medium text-navy">Real pattern, wrong explanation</h2>
        <p className="mt-2 max-w-[64ch] text-[14.5px] leading-6 text-ink-2">
          The gap in the pivot table is real, but it comes from something else: the Compressor product line or the number of lines on a quote. Acting on
          the belief itself would not move the win rate.
        </p>
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {wrongCause.map((h) => (
            <Card key={h.id} className="p-5">
              <div className="flex items-start justify-between gap-3">
                <h3 className="text-[16px] font-semibold text-ink">{h.business_title}</h3>
                <span className="font-mono text-[11px] text-ink-3">{h.ref}</span>
              </div>
              <p className="mt-2 text-[14px] leading-6 text-ink-2">{h.action}</p>
              <button type="button" onClick={() => onOpen(h.id)} className="mt-3 cursor-pointer text-xs font-medium text-steel hover:underline">
                What really explains it
              </button>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}
