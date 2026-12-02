export const pct = (x: number, d = 0) => `${(x * 100).toFixed(d)}%`;
export const n1 = (x: number) => x.toFixed(1);
export const eur = (x: number) => `€${x.toFixed(2)}`;

export const CATEGORY: Record<string, string> = {
  settlement_stands: "Settlement stands",
  resettle_corrected: "Resettle: feed corrected after settlement",
  resettle_open_error: "Resettle: feed still wrong, data team fixing",
};

export const MARKET: Record<string, string> = {
  match_result: "Match result",
  total_goals: "Total goals",
  first_goalscorer: "First goalscorer",
  total_corners: "Total corners",
  player_booked: "Player booked",
  set1_winner: "First set winner",
  player_points: "Player points",
};

export const SLOT: Record<string, string> = {
  score: "Regular-time score",
  first_scorer: "First goalscorer",
  corners: "Corners taken",
  set1_winner: "First set",
  reg_goals_home: "Home goals, regular time",
  reg_goals_away: "Away goals, regular time",
};

export function slotLabel(s: string): string {
  if (SLOT[s]) return SLOT[s];
  const [k, who] = s.split(":");
  if (who === undefined) return k.replace(/_/g, " ");
  return `${{ booked: "Booked", played: "Took part", points: "Points" }[k ?? ""] ?? k}: ${who}`;
}
