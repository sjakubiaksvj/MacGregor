import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table";
import { num, pct } from "@/lib/format";
import type { Chart } from "@/types";

const STEEL = "#5AA0DC"; // validated with cargo orange: CVD dE 19, chroma >= 0.1, contrast >= 3:1
const CARGO = "#F0784A";
const EXPECTED = "#3A5470"; // de-emphasis grey for the model-expected comparison bar
const GRID = "#1B2F43";
const INK2 = "#B6C4D2";
const INK3 = "#8698AB";

interface Row {
  label: string;
  value: number | null;
  expected: number | null;
  n: number | null;
  wins: number | null;
  highlight: boolean;
  adjusted: boolean;
}

function toRows(chart: Chart): Row[] {
  return chart.bars.map((b) => ({
    label: b.label,
    value: chart.unit === "count" ? (b.value ?? b.n ?? null) : (b.win_rate ?? null),
    expected: b.expected ?? null,
    n: b.n ?? null,
    wins: b.wins ?? null,
    highlight: Boolean(b.highlight),
    adjusted: Boolean(b.adjusted),
  }));
}

const isPctUnit = (c: Chart) => c.unit !== "count";

export function unitCaption(c: Chart): string {
  switch (c.unit) {
    case "share":
      return "Share of records";
    case "quotes":
      return "Share of all quotes";
    case "count":
      return "Number of accounts";
    case "win_rate_vs_expected":
      return "Actual vs model-expected win rate";
    default:
      return c.grain === "line" ? "Part-line win rate (decided)" : "Quote win rate (decided)";
  }
}

function fmt(c: Chart, v: number | null) {
  return isPctUnit(c) ? pct(v) : num(v);
}

function Truncated({ x, y, payload, maxChars }: { x?: number | string; y?: number | string; payload?: { value?: unknown }; maxChars: number }) {
  const full = String(payload?.value ?? "");
  const text = full.length > maxChars ? `${full.slice(0, maxChars - 1)}…` : full;
  return (
    <text x={x} y={y} dy={4} textAnchor="end" fill={INK2} fontSize={12}>
      <title>{full}</title>
      {text}
    </text>
  );
}

function TooltipBox({ active, payload, chart }: { active?: boolean; payload?: Array<{ payload: Row }>; chart: Chart }) {
  if (!active || !payload?.length) return null;
  const r = payload[0].payload;
  return (
    <div className="max-w-[280px] rounded-xl border border-line bg-card px-3 py-2 text-xs text-ink-2">
      <div className="mb-1 font-semibold text-ink">{r.label}</div>
      <div>
        {chart.unit === "count" ? "Accounts" : chart.unit === "win_rate" || chart.unit === "win_rate_vs_expected" ? "Win rate" : "Share"}:{" "}
        <span className="font-semibold text-ink">{fmt(chart, r.value)}</span>
        {r.adjusted && <span className="ml-1 text-steel">(like-for-like estimate)</span>}
      </div>
      {r.expected !== null && (
        <div>
          Model-expected: <span className="font-semibold text-ink">{pct(r.expected)}</span>
        </div>
      )}
      {r.n !== null && chart.unit !== "count" && (
        <div className="font-mono text-[11px] text-ink-3">
          n = {num(r.n)}
          {r.wins !== null ? ` · won ${num(r.wins)}` : ""}
        </div>
      )}
    </div>
  );
}

function Legend({ items }: { items: Array<{ color: string; label: string }> }) {
  return (
    <div className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-2">
      {items.map((i) => (
        <span key={i.label} className="inline-flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-md" style={{ background: i.color }} aria-hidden="true" />
          {i.label}
        </span>
      ))}
    </div>
  );
}

function useNarrow(px = 640) {
  const query = `(max-width: ${px}px)`;
  const [narrow, setNarrow] = useState(() => typeof window !== "undefined" && window.matchMedia(query).matches);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const on = () => setNarrow(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, [query]);
  return narrow;
}

export function WinRateChart({ chart }: { chart: Chart }) {
  const narrow = useNarrow();
  const rows = toRows(chart);
  const pctUnit = isPctUnit(chart);
  const values = rows.flatMap((r) => [r.value ?? 0, r.expected ?? 0]).concat(chart.baseline ?? 0);
  const rawMax = Math.max(...values);
  const xMax = pctUnit ? Math.min(1, Math.ceil((rawMax + 0.03) * 10) / 10) : Math.ceil((rawMax * 1.15) / 10) * 10;
  const step = pctUnit ? (xMax > 0.6 ? 0.2 : 0.1) : Math.max(10, Math.ceil(xMax / 5 / 10) * 10);
  const ticks: number[] = [];
  for (let t = 0; t <= xMax + 1e-9; t += step) ticks.push(Number(t.toFixed(4)));

  const longest = Math.max(...rows.map((r) => r.label.length));
  const maxChars = narrow ? 18 : 34;
  const yWidth = Math.min(narrow ? 128 : 232, Math.max(72, Math.min(longest, maxChars) * 6.7 + 12));
  const dense = rows.length > 12;
  const barSize = dense ? 12 : 16;
  const band = dense ? 24 : rows.length > 6 ? 30 : 36;
  const twoSeries = rows.some((r) => r.expected !== null);
  const height = rows.length * band * (twoSeries ? 1.4 : 1) + 56;

  // Label only the extremes; every value stays in the tooltip and the table view.
  const vals = rows.map((r) => r.value ?? -Infinity);
  const iMax = vals.indexOf(Math.max(...vals));
  const iMin = vals.indexOf(Math.min(...rows.map((r) => r.value ?? Infinity)));

  const hasHighlight = rows.some((r) => r.highlight);
  const legend = twoSeries
    ? [
        { color: STEEL, label: "Actual win rate" },
        { color: EXPECTED, label: "Model-expected for the same quotes" },
      ]
    : hasHighlight
      ? [
          { color: CARGO, label: "Compressor part families" },
          { color: STEEL, label: "Other part families" },
        ]
      : null;

  return (
    <div>
      {legend && <Legend items={legend} />}
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} layout="vertical" margin={{ top: 22, right: 56, bottom: 4, left: 4 }} barGap={2} barCategoryGap={dense ? 6 : 10}>
            <CartesianGrid horizontal={false} stroke={GRID} strokeWidth={1} />
            <XAxis
              type="number"
              domain={[0, xMax]}
              ticks={ticks}
              tickFormatter={(v: number) => (pctUnit ? `${Math.round(v * 100)}%` : num(v))}
              axisLine={{ stroke: "#2A4560" }}
              tickLine={false}
              fontSize={12}
            />
            <YAxis
              type="category"
              dataKey="label"
              width={yWidth}
              tickLine={false}
              axisLine={{ stroke: "#2A4560" }}
              interval={0}
              tick={(props: { x?: number | string; y?: number | string; payload?: { value?: unknown } }) => (
                <Truncated x={props.x} y={props.y} payload={props.payload} maxChars={maxChars} />
              )}
            />
            <Tooltip cursor={{ fill: "rgba(142,193,236,0.08)" }} content={<TooltipBox chart={chart} />} isAnimationActive={false} />
            {chart.baseline !== undefined && (
              <ReferenceLine
                x={chart.baseline}
                stroke="#EEF3F8"
                strokeWidth={1}
                label={{ value: `${chart.baseline_label ?? "Baseline"} ${pct(chart.baseline)}`, position: "top", fill: INK3, fontSize: 11 }}
              />
            )}
            <Bar dataKey="value" barSize={barSize} radius={[0, 4, 4, 0]} isAnimationActive={false} name="value">
              {rows.map((r) => (
                <Cell key={r.label} fill={r.highlight ? CARGO : STEEL} />
              ))}
              <LabelList
                dataKey="value"
                content={(p: { x?: number | string; y?: number | string; width?: number | string; height?: number | string; index?: number; value?: unknown }) => {
                  if (p.index !== iMax && p.index !== iMin) return null;
                  const x = Number(p.x) + Number(p.width) + 6;
                  const y = Number(p.y) + Number(p.height) / 2 + 4;
                  const label = fmt(chart, typeof p.value === "number" ? p.value : null);
                  // Solid card-coloured backing so the baseline and grid never run through the digits.
                  return (
                    <g>
                      <rect x={x - 3} y={y - 13} width={label.length * 7.4 + 6} height={18} fill="#0D1B29" />
                      <text x={x} y={y} fill={INK2} fontSize={12} fontWeight={600}>
                        {label}
                      </text>
                    </g>
                  );
                }}
              />
            </Bar>
            {twoSeries && <Bar dataKey="expected" barSize={barSize} radius={[0, 4, 4, 0]} fill={EXPECTED} isAnimationActive={false} name="expected" />}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/** Table twin of every chart (values are never gated behind hover). */
export function ChartTable({ chart }: { chart: Chart }) {
  const rows = toRows(chart);
  const twoSeries = rows.some((r) => r.expected !== null);
  return (
    <Table>
      <THead>
        <Tr>
          <Th>Bucket</Th>
          {chart.unit !== "count" && <Th className="text-right">n</Th>}
          {rows.some((r) => r.wins !== null) && <Th className="text-right">Won</Th>}
          <Th className="text-right">{chart.unit === "count" ? "Accounts" : chart.unit.startsWith("win_rate") ? "Win rate" : "Share"}</Th>
          {twoSeries && <Th className="text-right">Expected</Th>}
        </Tr>
      </THead>
      <TBody>
        {rows.map((r) => (
          <Tr key={r.label}>
            <Td className="text-ink">{r.label}</Td>
            {chart.unit !== "count" && <Td className="text-right">{num(r.n)}</Td>}
            {rows.some((x) => x.wins !== null) && <Td className="text-right">{num(r.wins)}</Td>}
            <Td className="text-right font-semibold text-ink">{fmt(chart, r.value)}</Td>
            {twoSeries && <Td className="text-right">{pct(r.expected)}</Td>}
          </Tr>
        ))}
      </TBody>
    </Table>
  );
}
