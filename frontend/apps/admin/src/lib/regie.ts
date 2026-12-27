// Control room: shapes of GET /api/regie (services/regie.py) and how the
// stations are laid out on the page.

export interface RegieStation {
  id: string;
  name: string;
  online: boolean;
  stale: boolean;
  card_present: boolean;
  /** The card on the reader names a player. */
  card_named: boolean;
  playing: boolean;
  game_external_id: string | null;
  player: { id: number | null; name: string | null } | null;
  /** The player was put here by hand (no card). */
  manual_player: boolean;
  /** A match was put here by hand, but this other player's card is on the reader. */
  other_card: string | null;
  opponent: { id: number; name: string; station_id: string | null; station_name: string | null } | null;
  /** The station it plays against (or faces in a scene). */
  partner_station_id: string | null;
  match: {
    match_id: string;
    round_name: string;
    lives: number | null;
    max_lives: number;
    result: "won" | "lost" | null;
  } | null;
  manual_match: string | null;
  /** The scenes a new round moves on. */
  scenes: string[];
  round: number | null;
  /** Why there is no "new round": quali | no_scene | other_station. */
  round_blocked: string | null;
}

export type MatchStatus = "running" | "ready" | "missing" | "open" | "waiting" | "done";

export interface RegieMatch {
  match_id: string;
  round: number;
  round_name: string;
  number: number;
  status: MatchStatus;
  players: {
    id: number;
    nickname: string;
    seed: number | null;
    lives: number | null;
    station_id: string | null;
    station_name: string | null;
  }[];
  max_lives: number;
  winner_id: number | null;
  waits_for: { take: "winner" | "loser"; round_name: string; number: number }[];
}

export interface RegieState {
  seeded: boolean;
  stations: RegieStation[];
  matches: RegieMatch[];
  progress: { done: number; total: number };
}

/**
 * Stations in their fixed order, opponents next to each other: [a, b] for a
 * pair, [a] for a station nobody plays against.
 */
export function stationRows(stations: RegieStation[]): RegieStation[][] {
  const used = new Set<string>();
  const rows: RegieStation[][] = [];
  for (const a of stations) {
    if (used.has(a.id)) continue;
    used.add(a.id);
    const b = stations.find((s) => s.id === a.partner_station_id && !used.has(s.id));
    // Both must agree, or a third station would be torn from its own opponent.
    if (b && (b.partner_station_id === a.id || b.partner_station_id === null)) {
      used.add(b.id);
      rows.push([a, b]);
    } else {
      rows.push([a]);
    }
  }
  return rows;
}
