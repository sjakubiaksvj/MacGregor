import { useEffect, useMemo, useRef, useState } from "react";
import { Area, AreaChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CardBars, MissingNote } from "@/components/BeliefCard";
import { IconArrow, ToneIcon } from "@/components/icons";
import { Card } from "@/components/ui/card";
import { F, HYP, verdictCounts } from "@/data";
import { DIM, type Filters, MIN_N, selectionTotals } from "@/lib/explore";
import { num, pct } from "@/lib/format";
import { RefText } from "@/lib/refs";
import { cn } from "@/lib/utils";
import type { Hypothesis, Tone } from "@/types";

const S = F.story;
const BASE = F.meta.baseline_win_rate;
const reduceMotion = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

export function scrollToSection(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "start" });
}

// Chart colours, checked for colour-blind separation on the dark card (#0d1b29). Text never wears them.
const C = { blue: "#4f93d0", orange: "#e0663a", sand: "#bb8d2f", teal: "#3fa894", slate: "#3e5670", grid: "#1b2f43", ink3: "#8698ab" };
const TONE_TEXT: Record<Tone, string> = { driver: "text-forest", partial: "text-steel", myth: "text-cargo", cannot: "text-fog" };
const TONE_BG: Record<Tone, string> = { driver: "bg-forest", partial: "bg-steel", myth: "bg-cargo", cannot: "bg-fog" };
const TONE_WORD: Record<Tone, string> = { driver: "Holds up", partial: "Partly", myth: "Other cause", cannot: "Can't tell" };

const p0 = (x: number) => `${Math.round(x * 100)}%`;

function Step({ id, n, title, lede, children }: { id: string; n: number; title: string; lede?: string; children: React.ReactNode }) {
  return (
    <section id={id} className="scroll-mt-20 pt-20 sm:pt-24" data-testid={`section-${id}`}>
      <div className="flex items-center gap-3">
        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-white text-[13px] font-bold text-[#0c2338]">{n}</span>
        <span className="text-[13px] font-medium text-ink-3">Step {n} of 4</span>
      </div>
      <h2 className="mt-3 max-w-[24ch] text-[30px] leading-[1.1] font-bold text-navy sm:text-[40px]">{title}</h2>
      {lede && <p className="mt-3 max-w-[62ch] text-[16px] leading-7 text-ink-2">{lede}</p>}
      <div className="mt-8">{children}</div>
    </section>
  );
}

function TipBox({ title, lines }: { title: string; lines: string[] }) {
  return (
    <div className="rounded-xl border border-line-strong bg-card-2 px-3 py-2 text-[12.5px]">
      <p className="font-semibold text-ink">{title}</p>
      {lines.map((l) => (
        <p key={l} className="text-ink-2">
          {l}
        </p>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Hero
// ---------------------------------------------------------------------------

function Hero({ onPick }: { onPick: (tone: Tone) => void }) {
  const c = verdictCounts();
  const stats: Array<{ tone: Tone; n: number; label: string; hint: string }> = [
    { tone: "driver", n: c.confirmed, label: "Hold up", hint: "True, even comparing like with like" },
    { tone: "partial", n: c.partly, label: "Partly", hint: "True for part of the story" },
    { tone: "myth", n: c.wrongCause, label: "Other cause", hint: "Real gap, wrong explanation" },
    { tone: "cannot", n: c.cannot, label: "Can't tell", hint: "The export does not record it" },
  ];
  return (
    <section className="hero-glow relative pt-14 pb-6 sm:pt-20">
      <p className="inline-flex items-center gap-2 rounded-full border border-line-strong bg-card/60 px-3.5 py-1.5 text-[12.5px] text-ink-2">
        <span className="bg-grad h-1.5 w-1.5 rounded-full" aria-hidden="true" />
        Dummy data · quotes Jan 2023 – Oct 2026
      </p>
      <h1 className="mt-6 max-w-[16ch] text-[44px] leading-[1.02] font-extrabold text-navy sm:text-[72px]">
        Why do we <span className="text-grad">win or lose</span> quotes?
      </h1>
      <p className="mt-6 max-w-[56ch] text-[17px] leading-7 text-ink-2 sm:text-[18px]">
        Sales gave us {F.meta.n_hypotheses} reasons for losing quotes. We checked every one against {num(F.meta.quotes)} real quotes, comparing like
        with like. This is what holds up, in four short steps.
      </p>
      <button
        type="button"
        onClick={() => scrollToSection("outcomes")}
        className="mt-8 inline-flex min-h-[48px] cursor-pointer items-center gap-2 rounded-full bg-navy px-6 text-[15px] font-semibold text-canvas transition-colors hover:bg-white"
      >
        See the findings <span aria-hidden="true">↓</span>
      </button>

      <div className="mt-14 grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {stats.map((s) => (
          <button
            key={s.tone}
            type="button"
            onClick={() => onPick(s.tone)}
            data-testid={`stat-${s.tone}`}
            className="group cursor-pointer rounded-3xl border border-line bg-card/80 p-5 text-left transition-colors hover:border-line-strong hover:bg-card-2 sm:p-6"
          >
            <span className={cn("block text-[44px] leading-none font-extrabold sm:text-[56px]", TONE_TEXT[s.tone])}>{s.n}</span>
            <span className="mt-3 flex items-center gap-1.5 text-[15px] font-semibold text-ink">
              <ToneIcon tone={s.tone} className={TONE_TEXT[s.tone]} />
              {s.label}
            </span>
            <span className="mt-1 block text-[13px] leading-snug text-ink-3">{s.hint}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Step 1: out of every 100 quotes
// ---------------------------------------------------------------------------

const OUTCOME_STYLE = [
  { dot: "bg-[#4f93d0]", words: "were won" },
  { dot: "bg-[#e0663a]", words: "were lost, and the salesperson logged why" },
  { dot: "border-2 border-[#e0663a] bg-transparent", words: "were lost with no reason logged" },
  { dot: "bg-[#3e5670]", words: "never got a decision: the customer went quiet or the project stopped" },
];

function Hundred() {
  const [hover, setHover] = useState<number | null>(null);
  const cells = S.outcomes.flatMap((o, k) => Array.from({ length: o.per100 }, () => k));
  const grid = useRef<HTMLDivElement>(null);
  const dots = useRef<Array<HTMLSpanElement | null>>([]);
  const frame = useRef(0);

  // The dots lean away from the cursor and swell a little: a ripple that follows the mouse.
  const move = (e: React.PointerEvent) => {
    if (reduceMotion() || e.pointerType !== "mouse") return;
    const x = e.clientX;
    const y = e.clientY;
    cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => {
      const R = 120;
      for (const d of dots.current) {
        if (!d) continue;
        const b = d.parentElement?.getBoundingClientRect();
        if (!b) continue;
        const dx = b.left + b.width / 2 - x;
        const dy = b.top + b.height / 2 - y;
        const dist = Math.hypot(dx, dy);
        if (dist > R) {
          d.style.transform = "";
          continue;
        }
        const f = (1 - dist / R) ** 2;
        const push = (14 * f) / Math.max(dist, 1);
        d.style.transform = `translate(${dx * push}px, ${dy * push}px) scale(${1 + 0.4 * f})`;
      }
    });
  };
  const leave = () => {
    cancelAnimationFrame(frame.current);
    for (const d of dots.current) if (d) d.style.transform = "";
    setHover(null);
  };
  useEffect(() => () => cancelAnimationFrame(frame.current), []);

  return (
    <Card className="grid gap-10 p-6 sm:p-10 lg:grid-cols-[minmax(0,420px)_minmax(0,1fr)] lg:items-center">
      <div
        ref={grid}
        className="grid grid-cols-10 gap-2 sm:gap-2.5"
        role="img"
        aria-label={S.outcomes.map((o) => `${o.per100} ${o.label}`).join(", ")}
        data-testid="waffle"
        onPointerMove={move}
        onPointerLeave={leave}
      >
        {cells.map((k, i) => (
          <span key={i} className="waffle-cell aspect-square" style={{ animationDelay: `${i * 8}ms` }} onPointerEnter={() => setHover(k)}>
            <span
              ref={(el) => {
                dots.current[i] = el;
              }}
              className={cn("dot-cell block h-full w-full rounded-full", OUTCOME_STYLE[k].dot, hover !== null && hover !== k && "opacity-15")}
            />
          </span>
        ))}
      </div>
      <ul className="space-y-2.5">
        {S.outcomes.map((o, k) => (
          <li key={o.label}>
            <button
              type="button"
              onMouseEnter={() => setHover(k)}
              onMouseLeave={() => setHover(null)}
              onFocus={() => setHover(k)}
              onBlur={() => setHover(null)}
              data-testid={`outcome-${k}`}
              className={cn(
                "flex w-full cursor-default items-center gap-4 rounded-2xl border px-4 py-3 text-left transition-colors",
                hover === k ? "border-line-strong bg-card-2" : "border-line bg-transparent",
              )}
            >
              <span className={cn("h-4 w-4 shrink-0 rounded-full", OUTCOME_STYLE[k].dot)} aria-hidden="true" />
              <span className="w-12 shrink-0 text-[28px] leading-none font-extrabold text-navy">{o.per100}</span>
              <span className="text-[15px] leading-snug text-ink-2">{OUTCOME_STYLE[k].words}</span>
            </button>
          </li>
        ))}
        <li className="px-1 pt-2 text-[13px] leading-5 text-ink-3">
          Out of {num(S.outcomes_total)} quotes with an outcome; {num(S.open_quotes)} still open are left out. The win rate counts only won and lost
          quotes: {pct(BASE)}. A quote that never got a decision is not a loss.
        </li>
      </ul>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Step 2: the big picture
// ---------------------------------------------------------------------------

function ChartCard({
  title,
  sub,
  foot,
  className,
  children,
  testid,
}: {
  title: string;
  sub: string;
  foot?: string;
  className?: string;
  children: React.ReactNode;
  testid?: string;
}) {
  return (
    <Card className={cn("flex flex-col p-6 sm:p-7", className)} data-testid={testid}>
      <h3 className="text-[20px] leading-snug font-bold text-navy">{title}</h3>
      <p className="mt-1 text-[14px] leading-6 text-ink-2">{sub}</p>
      <div className="mt-5 flex-1">{children}</div>
      {foot && <p className="mt-4 text-[12.5px] leading-5 text-ink-3">{foot}</p>}
    </Card>
  );
}

/** Each tested belief: how many points less often the blamed group wins, like for like (or at first sight). */
function Movers({ onOpen }: { onOpen: (id: string) => void }) {
  const [fair, setFair] = useState(true);
  const rows = F.hypotheses
    .filter((h) => h.card.fair_test)
    .map((h) => ({ h, v: (fair ? h.card.fair_test?.fair : h.card.fair_test?.first) ?? 0 }))
    .sort((a, b) => b.v - a.v);
  const max = 30;
  return (
    <ChartCard
      testid="fair-test"
      title="What really moves the win rate?"
      sub={
        fair
          ? "How much less often the quotes sales blame are won, compared with similar quotes. Orange bars shrink to nothing: that gap had another cause."
          : "The same gaps as a simple pivot table shows them, before comparing like with like. Almost everything looks true."
      }
      foot="Points = difference in win rate between the two groups. Click a belief for its full story."
      className="lg:col-span-2"
    >
      <div className="mb-5 inline-flex rounded-full border border-line-strong p-1" role="group" aria-label="Which comparison to show">
        {[
          { on: false, label: "At first sight", id: "first" },
          { on: true, label: "Like for like", id: "fair" },
        ].map((m) => (
          <button
            key={m.id}
            type="button"
            aria-pressed={fair === m.on}
            data-testid={`mode-${m.id}`}
            onClick={() => setFair(m.on)}
            className={cn(
              "min-h-[36px] cursor-pointer rounded-full px-4 text-[13.5px] font-semibold transition-colors",
              fair === m.on ? "bg-navy text-canvas" : "text-ink-2 hover:text-ink",
            )}
          >
            {m.label}
          </button>
        ))}
      </div>
      <ul className="space-y-1">
        {rows.map(({ h, v }) => (
          <li key={h.id}>
            <button
              type="button"
              onClick={() => onOpen(h.id)}
              data-testid={`fair-${h.id}`}
              aria-label={`${h.card.short}: ${Math.abs(v) < 1.5 ? "no real difference" : `${Math.abs(v).toFixed(1)} points ${v > 0 ? "lower" : "higher"}`}. Open.`}
              className="group grid w-full cursor-pointer grid-cols-[minmax(0,140px)_minmax(0,1fr)] items-center gap-4 rounded-xl px-2 py-1.5 text-left hover:bg-card-2 sm:grid-cols-[210px_minmax(0,1fr)]"
            >
              <span className="truncate text-[14px] font-medium text-ink group-hover:text-steel">{h.card.short}</span>
              <span className="relative flex h-7 items-center">
                <span
                  className={cn("fair-bar h-3.5 rounded-full", fair ? TONE_BG[h.tone] : "bg-steel-chart")}
                  style={{ width: `${Math.max(0.8, (Math.max(0, v) / max) * 80)}%` }}
                  aria-hidden="true"
                />
                <span className="ml-2.5 text-[13px] whitespace-nowrap text-ink-2 tabular-nums">
                  {Math.abs(v) < 1.5 ? "no real gap" : `${Math.abs(v).toFixed(1)} pts ${v > 0 ? "lower" : "higher"}`}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
      <div className="mt-4 flex flex-wrap gap-4 text-[12.5px] text-ink-3">
        {fair ? (
          <>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-forest" /> Holds up
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-cargo" /> Gap has another cause
            </span>
          </>
        ) : (
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-steel-chart" /> Simple pivot, no comparison
          </span>
        )}
      </div>
    </ChartCard>
  );
}

function DaysChart() {
  const first = S.days[0];
  const last = S.days[S.days.length - 1];
  return (
    <ChartCard
      testid="chart-days"
      title="Every day of waiting costs us"
      sub={`Answered within a day, ${p0(first.rate)} of quotes are won. After 11 days or more, ${p0(last.rate)}.`}
      foot={`${num(S.days_n)} won or lost quotes where the customer's request date was logged (the Sept 2025 batch with false dates left out). It holds up like for like.`}
    >
      <div className="h-[230px]">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={S.days} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
            <defs>
              <linearGradient id="daysFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={C.blue} stopOpacity={0.45} />
                <stop offset="100%" stopColor={C.blue} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke={C.grid} vertical={false} />
            <XAxis dataKey="label" tickLine={false} axisLine={false} tickMargin={8} />
            <YAxis domain={[0.15, 0.5]} ticks={[0.2, 0.3, 0.4, 0.5]} tickFormatter={p0} tickLine={false} axisLine={false} />
            <Tooltip
              cursor={{ stroke: "#2a4560" }}
              content={({ active, payload }) =>
                active && payload?.[0] ? (
                  <TipBox title={`${payload[0].payload.label} days to answer`} lines={[`${pct(payload[0].payload.rate)} won`, `${num(payload[0].payload.n)} quotes`]} />
                ) : null
              }
            />
            <Area type="monotone" dataKey="rate" stroke={C.blue} strokeWidth={2} fill="url(#daysFill)" dot={{ r: 3, fill: C.blue, strokeWidth: 0 }} activeDot={{ r: 5 }} isAnimationActive={false} />
          </AreaChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-1 text-center text-[12px] text-ink-3">Days from the customer's request to our quote</p>
    </ChartCard>
  );
}

function ReasonsChart() {
  const keep = ["No reason given", "Offer expired", "Price", "Delivery time or place"];
  const rest = S.loss_reasons.filter((r) => !keep.includes(r.label));
  const data = [
    ...S.loss_reasons.filter((r) => keep.includes(r.label)),
    { label: "Something else", n: rest.reduce((a, r) => a + r.n, 0), share: rest.reduce((a, r) => a + r.share, 0) },
  ];
  const color: Record<string, string> = {
    "No reason given": C.slate,
    Price: C.orange,
    "Offer expired": C.blue,
    "Something else": C.sand,
    "Delivery time or place": C.teal,
  };
  const order = ["No reason given", "Price", "Offer expired", "Something else", "Delivery time or place"];
  data.sort((a, b) => order.indexOf(a.label) - order.indexOf(b.label));
  const none = data.find((d) => d.label === "No reason given");
  const price = data.find((d) => d.label === "Price");
  return (
    <ChartCard
      testid="chart-reasons"
      title="Why “lost” quotes are lost"
      sub={`Price is named on only ${p0(price?.share ?? 0)} of lost quotes. On ${p0(none?.share ?? 0)} nobody wrote down a reason at all.`}
      foot={`${num(S.lost_total)} quotes marked lost. “Something else”: ${rest.map((r) => `${r.label.toLowerCase()} ${p0(r.share)}`).join(", ")}.`}
    >
      <div className="grid items-center gap-5 sm:grid-cols-[180px_minmax(0,1fr)]">
        <div className="relative mx-auto h-[180px] w-[180px]">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie data={data} dataKey="n" nameKey="label" innerRadius={58} outerRadius={86} paddingAngle={2} stroke="none" isAnimationActive={false} startAngle={90} endAngle={-270}>
                {data.map((d) => (
                  <Cell key={d.label} fill={color[d.label]} />
                ))}
              </Pie>
              <Tooltip
                content={({ active, payload }) =>
                  active && payload?.[0] ? (
                    <TipBox title={String(payload[0].payload.label)} lines={[`${pct(payload[0].payload.share)} of lost quotes`, `${num(payload[0].payload.n)} quotes`]} />
                  ) : null
                }
              />
            </PieChart>
          </ResponsiveContainer>
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-[28px] leading-none font-extrabold text-navy">{p0(none?.share ?? 0)}</span>
            <span className="mt-1 text-[11.5px] text-ink-3">no reason</span>
          </div>
        </div>
        <ul className="space-y-2">
          {data.map((d) => (
            <li key={d.label} className="flex items-center gap-2.5 text-[14px]">
              <span className="h-3 w-3 shrink-0 rounded-full" style={{ background: color[d.label] }} aria-hidden="true" />
              <span className="flex-1 text-ink-2">{d.label}</span>
              <span className="font-semibold text-ink tabular-nums">{p0(d.share)}</span>
            </li>
          ))}
        </ul>
      </div>
    </ChartCard>
  );
}

function OfficeChart() {
  const max = Math.max(...S.offices.map((o) => o.rate));
  const top = S.offices[0];
  const low = S.offices[S.offices.length - 1];
  return (
    <ChartCard
      testid="chart-offices"
      title="Win rate by sales office"
      sub={`From ${p0(top.rate)} in ${top.label} to ${p0(low.rate)} at the ${low.label}, which sells only compressors.`}
      foot="Simple win rates. Offices sell different products to different customers, so this shows where to look, not who sells better."
    >
      <ul className="space-y-2.5">
        {S.offices.map((o) => (
          <li key={o.label} className="grid grid-cols-[minmax(0,130px)_minmax(0,1fr)_44px] items-center gap-3 text-[13.5px]" title={`${num(o.n)} quotes`}>
            <span className="truncate text-ink-2">{o.label}</span>
            <span className="relative h-3 rounded-full bg-wash">
              <span className="absolute inset-y-0 left-0 rounded-full bg-steel-chart" style={{ width: `${(o.rate / max) * 100}%` }} />
              <span className="absolute -inset-y-1 w-px bg-ink-2" style={{ left: `${(BASE / max) * 100}%` }} aria-hidden="true" />
            </span>
            <span className="text-right font-semibold text-ink tabular-nums">{p0(o.rate)}</span>
          </li>
        ))}
      </ul>
      <p className="mt-3 flex items-center gap-2 text-[12.5px] text-ink-3">
        <span className="h-3 w-px bg-ink-2" aria-hidden="true" /> all offices, {pct(BASE)}
      </p>
    </ChartCard>
  );
}

function TimeChart() {
  const data = S.quarters;
  const rates = data.filter((d) => d.n >= 200).map((d) => d.rate);
  return (
    <ChartCard
      testid="chart-time"
      title="Win rate over time"
      sub={`Flat: every full quarter sits between ${p0(Math.min(...rates))} and ${p0(Math.max(...rates))}. Nothing says we got better or worse.`}
      foot={`Won or lost quotes by the quarter they were created. ${num(S.quarters_excluded)} quotes from the Sept 2025 batch have false dates and are left out. The last point covers October 2026 only.`}
      className="lg:col-span-2"
    >
      <div className="h-[220px]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -18 }}>
            <CartesianGrid stroke={C.grid} vertical={false} />
            <XAxis dataKey="label" tickLine={false} axisLine={false} tickMargin={8} interval="preserveStartEnd" minTickGap={24} />
            <YAxis domain={[0.2, 0.6]} ticks={[0.2, 0.3, 0.4, 0.5, 0.6]} tickFormatter={p0} tickLine={false} axisLine={false} />
            <ReferenceLine y={BASE} stroke={C.ink3} strokeDasharray="4 4" />
            <Tooltip
              cursor={{ stroke: "#2a4560" }}
              content={({ active, payload }) =>
                active && payload?.[0] ? <TipBox title={String(payload[0].payload.label)} lines={[`${pct(payload[0].payload.rate)} won`, `${num(payload[0].payload.n)} quotes`]} /> : null
              }
            />
            <Line type="monotone" dataKey="rate" stroke={C.sand} strokeWidth={2} dot={{ r: 3, fill: C.sand, strokeWidth: 0 }} activeDot={{ r: 5 }} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-1 flex items-center justify-end gap-2 text-[12px] text-ink-3">
        <span className="w-5 border-t border-dashed border-ink-3" aria-hidden="true" /> average, {pct(BASE)}
      </p>
    </ChartCard>
  );
}

// ---------------------------------------------------------------------------
// Step 3: belief by belief
// ---------------------------------------------------------------------------

function Beliefs({ selected, onSelect, onOpen }: { selected: string; onSelect: (id: string) => void; onOpen: (id: string) => void }) {
  const h: Hypothesis = HYP[selected];
  const keep = h.cannot_say.slice(0, 2);
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
      <ul className="grid grid-cols-1 gap-1 sm:grid-cols-2 lg:grid-cols-1" aria-label="The 16 beliefs">
        {F.hypotheses.map((b) => (
          <li key={b.id}>
            <button
              type="button"
              onClick={() => onSelect(b.id)}
              aria-pressed={b.id === selected}
              data-testid={`belief-${b.id}`}
              className={cn(
                "flex w-full cursor-pointer items-center gap-3 rounded-2xl border px-3.5 py-2.5 text-left transition-colors",
                b.id === selected ? "border-line-strong bg-card-2" : "border-transparent hover:bg-card",
              )}
            >
              <span className="w-8 shrink-0 font-mono text-[11.5px] text-ink-3">{b.id}</span>
              <span className={cn("min-w-0 flex-1 truncate text-[14.5px]", b.id === selected ? "font-semibold text-ink" : "text-ink-2")}>{b.card.short}</span>
              <ToneIcon tone={b.tone} className={cn("shrink-0", TONE_TEXT[b.tone])} width={16} height={16} />
              <span className="sr-only">{TONE_WORD[b.tone]}</span>
            </button>
          </li>
        ))}
      </ul>

      <Card className="p-6 sm:p-8" data-testid="belief-panel">
        <div className="flex flex-wrap items-center gap-3">
          <span className={cn("inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[13px] font-semibold text-canvas", TONE_BG[h.tone])}>
            <ToneIcon tone={h.tone} />
            {h.verdict}
          </span>
          <span className="font-mono text-[11.5px] text-ink-3">{h.ref}</span>
        </div>
        <p className="mt-5 text-[14px] text-ink-3">Sales say</p>
        <p className="mt-1 text-[24px] leading-snug font-bold text-navy sm:text-[28px]" data-testid="belief-quote">
          “{h.belief}”
        </p>
        <p className="mt-4 max-w-[68ch] text-[16.5px] leading-7 text-ink">{h.headline}</p>

        <div className="mt-6 rounded-2xl border border-line bg-canvas/40 p-5">{h.card.missing ? <MissingNote text={h.card.missing} /> : <CardBars h={h} />}</div>

        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <div className="rounded-2xl border border-line p-5">
            <h4 className="text-[14px] font-bold text-navy">Why we say so</h4>
            <p className="mt-2 text-[14.5px] leading-6 text-ink-2">
              <RefText text={h.narrative} onOpen={onSelect} />
            </p>
          </div>
          <div className="rounded-2xl border border-line p-5">
            <h4 className="text-[14px] font-bold text-navy">Keep in mind</h4>
            <ul className="mt-2 space-y-2 text-[14.5px] leading-6 text-ink-2">
              {keep.map((k) => (
                <li key={k}>{k}</li>
              ))}
            </ul>
          </div>
        </div>
        <div className="mt-4 rounded-2xl border border-line p-5">
          <h4 className="text-[14px] font-bold text-navy">What to do</h4>
          <p className="mt-2 text-[14.5px] leading-6 text-ink">
            <RefText text={h.action} onOpen={onSelect} />
          </p>
        </div>
        <button
          type="button"
          onClick={() => onOpen(h.id)}
          data-testid="belief-full"
          className="mt-6 inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-full border border-line-strong px-5 text-[14px] font-semibold text-ink hover:bg-card-2"
        >
          See the full analysis <IconArrow />
        </button>
      </Card>
    </div>
  );
}

function FirstActions({ onPlaybook, onOpen }: { onPlaybook: () => void; onOpen: (id: string) => void }) {
  return (
    <div className="mt-12">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h3 className="text-[24px] font-bold text-navy">Start with these three</h3>
        <button type="button" onClick={onPlaybook} className="cursor-pointer text-[14px] font-semibold text-steel hover:underline">
          See all {F.playbook.length} actions
        </button>
      </div>
      <ol className="mt-4 grid gap-4 md:grid-cols-3">
        {F.playbook.slice(0, 3).map((l) => (
          <li key={l.rank}>
            <Card className="flex h-full flex-col p-6">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-white text-[14px] font-bold text-[#0c2338]">{l.rank}</span>
              <h4 className="mt-4 text-[17px] leading-snug font-bold text-ink">{l.lever}</h4>
              <p className="mt-2 flex-1 text-[14.5px] leading-6 text-ink-2">
                <RefText text={l.do} onOpen={onOpen} />
              </p>
            </Card>
          </li>
        ))}
      </ol>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Step 4: what makes a quote win? (simple win rates of past quotes, not a forecast)
// ---------------------------------------------------------------------------

const PICKERS: Array<{ key: string; label: string; take: number[] }> = [
  { key: "days", label: "How fast we answered", take: [0, 1, 2, 3] },
  { key: "lines", label: "Part lines on the quote", take: [0, 1, 2, 3] },
  { key: "tier", label: "Customer", take: [0, 1, 2, 3, 4] },
  { key: "product", label: "Product line", take: [0, 1, 2, 3] },
];

function Ring({ rate, n }: { rate: number | null; n: number }) {
  const r = 78;
  const len = 2 * Math.PI * r;
  const v = rate ?? 0;
  return (
    <div className="relative h-[220px] w-[220px]">
      <svg viewBox="0 0 200 200" className="h-full w-full -rotate-90" aria-hidden="true">
        <defs>
          <linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#5aa0dc" />
            <stop offset="45%" stopColor="#8fd6c9" />
            <stop offset="75%" stopColor="#f3c38a" />
            <stop offset="100%" stopColor="#f0784a" />
          </linearGradient>
        </defs>
        <circle cx="100" cy="100" r={r} fill="none" stroke="#1b2f43" strokeWidth="16" />
        <circle
          cx="100"
          cy="100"
          r={r}
          fill="none"
          stroke={rate === null ? "#2a4560" : "url(#ringGrad)"}
          strokeWidth="16"
          strokeLinecap="round"
          strokeDasharray={`${len * v} ${len}`}
          style={{ transition: "stroke-dasharray 0.6s cubic-bezier(0.2,0.8,0.2,1)" }}
        />
        <line x1={100 + r - 12} y1="100" x2={100 + r + 12} y2="100" stroke="#eef3f8" strokeWidth="2.5" transform={`rotate(${BASE * 360} 100 100)`} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="text-[48px] leading-none font-extrabold text-navy" data-testid="ring-rate">
          {rate === null ? "–" : p0(rate)}
        </span>
        <span className="mt-1.5 text-[13px] text-ink-3">{rate === null ? "too few quotes" : "of these were won"}</span>
        <span className="mt-0.5 text-[12px] text-ink-3" data-testid="ring-n">
          {num(n)} past quotes
        </span>
      </div>
    </div>
  );
}

function TryIt() {
  const [pick, setPick] = useState<Record<string, number | null>>({ days: null, lines: null, tier: null, product: null });
  const filters: Filters = useMemo(
    () => Object.fromEntries(Object.entries(pick).flatMap(([k, v]) => (v === null ? [] : [[k, [v]]]))),
    [pick],
  );
  const t = useMemo(() => selectionTotals(filters), [filters]);
  const rate = t.n >= MIN_N ? t.w / t.n : null;
  const gap = rate === null ? 0 : (rate - BASE) * 100;
  return (
    <Card className="grid gap-8 p-6 sm:p-10 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center" data-testid="try-it">
      <div className="space-y-6">
        {PICKERS.map((p) => {
          const d = DIM[p.key];
          return (
            <fieldset key={p.key}>
              <legend className="text-[14px] font-semibold text-ink">{p.label}</legend>
              <div className="mt-2.5 flex flex-wrap gap-2">
                {[null, ...p.take].map((i) => {
                  const on = pick[p.key] === i;
                  return (
                    <button
                      key={i ?? "any"}
                      type="button"
                      aria-pressed={on}
                      data-testid={`try-${p.key}-${i ?? "any"}`}
                      onClick={() => setPick((s) => ({ ...s, [p.key]: i }))}
                      className={cn(
                        "min-h-[36px] cursor-pointer rounded-full border px-3.5 text-[13.5px] transition-colors",
                        on ? "border-transparent bg-navy font-semibold text-canvas" : "border-line-strong text-ink-2 hover:border-ink-3 hover:text-ink",
                      )}
                    >
                      {i === null ? "Any" : d.values[i].replace(/ \(.*\)$/, "")}
                    </button>
                  );
                })}
              </div>
            </fieldset>
          );
        })}
      </div>
      <div className="flex flex-col items-center gap-4">
        <Ring rate={rate} n={t.n} />
        <p className="max-w-[270px] text-center text-[14px] leading-6 text-ink-2">
          {rate === null
            ? `Fewer than ${MIN_N} past quotes match. Pick fewer options.`
            : Math.abs(gap) < 1
              ? `About the same as all quotes (${pct(BASE)}, the white tick).`
              : `${Math.abs(gap).toFixed(0)} points ${gap > 0 ? "above" : "below"} all quotes (${pct(BASE)}, the white tick).`}
        </p>
        <p className="rounded-full border border-line px-3 py-1 text-[12px] text-ink-3">How past quotes like this ended. Not a forecast.</p>
      </div>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Trust
// ---------------------------------------------------------------------------

function Trust({ onData }: { onData: () => void }) {
  const ai = F.meta.ai_provenance;
  const cannot = F.hypotheses.filter((h) => h.tone === "cannot");
  const cards = [
    {
      title: "What we fixed first",
      items: F.data_traps.slice(0, 4).map((t) => t.title),
      more: `${F.data_traps.length} traps in the export were found and fixed before any number was counted.`,
    },
    {
      title: "What the data can't tell us",
      items: [
        `${cannot.map((h) => h.card.short).join(", ")}: the export does not record what these need.`,
        "Half of the lost quotes have no loss reason, so “why” comes from patterns, not from customers.",
        "Stock is one snapshot taken after every quote was decided, so it cannot explain a result.",
      ],
      more: "Every finding is a pattern in past quotes. The suggested trials are how to prove cause.",
    },
    {
      title: "How AI was used",
      items: [ai.narratives, ai.part_taxonomy],
      more: "The statistics are plain code. AI wrote words, never numbers: each number it used was checked against the analysis.",
    },
  ];
  return (
    <section id="trust" className="scroll-mt-20 pt-20 sm:pt-24" data-testid="section-trust">
      <h2 className="max-w-[24ch] text-[30px] leading-[1.1] font-bold text-navy sm:text-[40px]">Can I trust this?</h2>
      <p className="mt-3 max-w-[62ch] text-[16px] leading-7 text-ink-2">Honest about the data: what we cleaned, what we could not see, and where AI helped.</p>
      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {cards.map((c) => (
          <Card key={c.title} className="flex flex-col p-6">
            <span className="bg-grad h-1 w-10 rounded-full" aria-hidden="true" />
            <h3 className="mt-4 text-[18px] font-bold text-navy">{c.title}</h3>
            <ul className="mt-3 flex-1 space-y-2.5 text-[14px] leading-6 text-ink-2">
              {c.items.map((i) => (
                <li key={i} className="flex gap-2">
                  <span className="mt-2.5 h-1 w-1 shrink-0 rounded-full bg-ink-3" aria-hidden="true" />
                  <span>{i}</span>
                </li>
              ))}
            </ul>
            <p className="mt-4 border-t border-line pt-3 text-[13px] leading-5 text-ink-3">{c.more}</p>
          </Card>
        ))}
      </div>
      <button
        type="button"
        onClick={onData}
        data-testid="trust-more"
        className="mt-6 inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-full border border-line-strong px-5 text-[14px] font-semibold text-ink hover:bg-card-2"
      >
        How we checked the data <IconArrow />
      </button>
    </section>
  );
}

// ---------------------------------------------------------------------------

export function Findings({
  onOpen,
  onPlaybook,
  onExplore,
  onData,
}: {
  onOpen: (id: string) => void;
  onPlaybook: () => void;
  onExplore: () => void;
  onData: () => void;
}) {
  const [selected, setSelected] = useState("H1");
  const pickTone = (tone: Tone) => {
    const first = F.hypotheses.find((h) => h.tone === tone);
    if (first) setSelected(first.id);
    scrollToSection("beliefs");
  };
  return (
    <>
      <Hero onPick={pickTone} />

      <Step id="outcomes" n={1} title="Out of every 100 quotes we send…" lede="Before asking why we lose, look at what actually happens to a quote. Move the mouse over the dots, or hover a row to find its dots.">
        <Hundred />
      </Step>

      <Step id="charts" n={2} title="The big picture" lede="Five charts, one message each. Hover any point for the numbers behind it.">
        <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-2">
          <Movers onOpen={onOpen} />
          <DaysChart />
          <ReasonsChart />
          <OfficeChart />
          <div className="flex flex-col justify-center rounded-3xl border border-dashed border-line-strong p-7">
            <h3 className="text-[20px] font-bold text-navy">Want your own office or customer?</h3>
            <p className="mt-2 text-[14.5px] leading-6 text-ink-2">Filter every quote by office, product line, customer, speed, size and price, and see where you win.</p>
            <button
              type="button"
              onClick={onExplore}
              data-testid="explore-cta"
              className="mt-5 inline-flex min-h-[44px] w-fit cursor-pointer items-center gap-2 rounded-full bg-navy px-5 text-[14px] font-semibold text-canvas hover:bg-white"
            >
              Explore all quotes <IconArrow />
            </button>
          </div>
          <TimeChart />
        </div>
      </Step>

      <Step id="beliefs" n={3} title="Belief by belief" lede="Pick a belief. Each one has a verdict, the numbers, why we say so and what to do about it.">
        <Beliefs selected={selected} onSelect={setSelected} onOpen={onOpen} />
        <FirstActions onPlaybook={onPlaybook} onOpen={onOpen} />
      </Step>

      <Step
        id="try"
        n={4}
        title="What makes a quote win?"
        lede="Choose a kind of quote and see how often quotes like it were won in the past. Try a fast, short quote, then a slow, long one."
      >
        <TryIt />
      </Step>

      <Trust onData={onData} />
    </>
  );
}
