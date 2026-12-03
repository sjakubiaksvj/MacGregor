export type Mode = "raw" | "controlled";
export type Tone = "driver" | "partial" | "myth" | "cannot";
export type Unit = "win_rate" | "share" | "count" | "quotes" | "win_rate_vs_expected";

export interface Side {
  label: string;
  n?: number | null;
  wins?: number | null;
  win_rate?: number | null;
  adjusted?: boolean;
}

export interface Comparison {
  title: string;
  a: Side;
  b: Side;
  gap_pp?: number | null;
  p_value?: number | null;
  p_value_model?: number | null;
  p_value_interaction?: number | null;
  p_value_test?: number | null;
  odds_ratio_model?: number | null;
  adjusted?: boolean;
  model_n?: number | null;
  method?: string;
  test?: string;
}

export interface Bar {
  label: string;
  n?: number | null;
  wins?: number | null;
  win_rate?: number | null;
  value?: number | null;
  expected?: number | null;
  highlight?: boolean;
  adjusted?: boolean;
}

export interface Chart {
  title: string;
  bars: Bar[];
  unit: Unit;
  grain: "line" | "quote";
  baseline?: number;
  baseline_label?: string;
}

export interface SegmentRow {
  segment: string;
  n?: number;
  win_rate?: number | null;
  a_n?: number;
  a_win_rate?: number | null;
  b_n?: number;
  b_win_rate?: number | null;
  gap_pp?: number | null;
  small_sample?: boolean;
}

export interface Breakdowns {
  a_label: string;
  b_label: string;
  service_package: SegmentRow[];
  plant: SegmentRow[];
}

export interface ModelTerm {
  term: string;
  coef?: number | null;
  odds_ratio: number | null;
  or_ci_low: number | null;
  or_ci_high: number | null;
  p_value: number | null;
}

export interface CardRow {
  label: string;
  rate: number | null;
  n?: number | null;
}

export interface CardView {
  title: string;
  unit: "quote" | "line" | "share";
  rows: CardRow[];
}

/** What a sales manager sees first: the belief as a plain question, and at most two small comparisons. */
export interface FairTest {
  /** Points fewer won by the group sales blame (negative: it wins more), at first sight and like for like. */
  first: number;
  fair: number;
  first_groups: [string, string];
  fair_groups: [string, string];
}

export interface BeliefCardData {
  question: string;
  short: string;
  missing: string | null;
  views: CardView[];
  fair_test: FairTest | null;
}

export interface Hypothesis {
  id: string;
  ref: string;
  pillar: string;
  business_title: string;
  belief: string;
  why_sales_believe: string;
  claim: string;
  grain: string;
  grain_reason: string;
  population: string;
  raw: Comparison;
  controlled: Comparison;
  chart: { raw: Chart; controlled: Chart };
  stats: Record<string, unknown>;
  breakdowns: Breakdowns;
  cannot_say: string[];
  action: string;
  headline: string;
  narrative: string;
  verdict: string;
  tone: Tone;
  raw_verdict: string;
  flips: boolean;
  narrative_source: string;
  card: BeliefCardData;
}

export interface Pillar {
  id: string;
  title: string;
  blurb: string;
}

export interface Lever {
  rank: number;
  lever: string;
  refs: string[];
  do: string;
  evidence: string;
  owner: string;
}

export interface DataTrap {
  id: string;
  title: string;
  severity: string;
  what: string;
  fix: string;
  numbers: Record<string, unknown>;
}

export interface ModelTable {
  label: string;
  formula: string;
  n: number;
  pseudo_r2: number;
  terms: ModelTerm[];
}

export interface LrTest {
  test: string;
  lr_stat: number;
  dof: number;
  p_value: number;
}

export interface Meta {
  title: string;
  subtitle: string;
  generated_at: string;
  data_extract_date: string;
  data_note: string;
  quotes: number;
  decided_quotes: number;
  won_quotes: number;
  baseline_win_rate: number;
  line_baseline_win_rate: number;
  decided_part_lines: number;
  n_hypotheses: number;
  verdict_counts: Record<string, number>;
  outcome_definition: string;
  ai_provenance: Record<string, string>;
  facts_hash: string;
  narrative_source: string;
  narratives_grounded?: number;
  executive_summary_source?: string;
}

export interface Findings {
  meta: Meta;
  pillars: Pillar[];
  hygiene: Record<string, unknown>;
  data_traps: DataTrap[];
  hypotheses: Hypothesis[];
  models: {
    main: ModelTable;
    time: ModelTable;
    line_price: ModelTable;
    lr_tests: Record<string, LrTest>;
    pretty_terms: Record<string, string>;
  };
  playbook: Lever[];
  executive_summary: string;
  explore: ExploreData;
  story: StoryData;
}

export interface ExploreDim {
  key: string;
  label: string;
  values: string[];
  belief: string | null;
  note: string | null;
}

export interface ExploreAccount {
  name: string;
  group: string;
  tier: string;
  watch: boolean;
}

/** Decided quotes, one base-36 code per quote per column ("account" uses two characters). */
export interface ExploreData {
  note: string;
  n: number;
  undated: number;
  no_decision: number;
  dims: ExploreDim[];
  accounts: ExploreAccount[];
  cols: Record<string, string>;
}

export interface StoryPoint {
  label: string;
  n: number;
  rate: number;
  code?: string;
}

/** Plain counts for the overview charts (descriptive only). */
export interface StoryData {
  outcomes: Array<{ label: string; n: number; per100: number }>;
  outcomes_total: number;
  open_quotes: number;
  lost_total: number;
  loss_reasons: Array<{ label: string; n: number; share: number }>;
  days: StoryPoint[];
  days_n: number;
  quarters: StoryPoint[];
  quarters_excluded: number;
  offices: StoryPoint[];
}
