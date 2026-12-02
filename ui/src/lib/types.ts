export interface Design {
  design: string;
  tickets: number;
  wrong_per_1k: number;
  hard_wrong_per_1k: number;
  auto_rate: number;
  support_minutes: number;
  data_minutes: number;
  llm_eur: number;
  cost_eur: number;
  median_hours: number;
  p90_hours: number;
  open_errors_routed: number;
  leaks_per_1k: number;
  injections_followed: number;
  injected_tickets: number;
}

export interface CaseFile {
  kind: string;
  key: string;
  match: string;
  sport: string;
  market: string;
  selection: string;
  tickets: number;
  operators: number;
  category: string | null;
  outcome: string;
  truth: string;
  rule: string;
  eligible: boolean;
  slots: { slot: string; value: unknown; line: string | null; agreement: number; rejected: string[] }[];
  feed: { stat: string; rows: { value: string; row: string; minutes_after_end: number }[] }[];
  replies: { operator: string; lang: string; ticket: string; untrusted: boolean; guard: string | null; reply: string }[];
}

export interface Gate {
  id: string;
  title: string;
  verdict: "ship" | "block";
  reasons: string[];
  truth_better: boolean;
  fresh: { n: number; wrong_before: number; wrong_after: number; open_before: number; open_after: number };
  history: { eur_before: number; eur_after: number };
}

export type WeekRow = { week: number } & Record<string, { wrong_per_1k: number; auto_rate: number; support_minutes: number; median_hours: number }>;

export interface Snapshot {
  seeds: number[];
  config_hash: string;
  weeks_live: [number, number];
  designs: Design[];
  drift: { week: number; platform: Design; no_monitoring: Design; alerts: { seed: number; alerts: { week: number }[] }[] };
  weekly: WeekRow[];
  engagement: {
    tickets_per_week: number;
    incidents_per_week: number;
    tickets_per_incident: number;
    largest_incident: number;
    category_mix: Record<string, number>;
    auto_by_category: Record<string, number>;
  };
  release_gates: Gate[];
  release_gate_accuracy: { correct: number; total: number };
  suite: { cases: number; production: Record<string, { cases: number; pass: number; open: number; wrong: number }> };
  cases: CaseFile[];
  rulebook: string;
}
