// The dock inside OBS: types of /api/obs and what is on air (pure, tested).

export interface ObsScene {
  uuid: string;
  name: string;
  items: { id: string }[];
}
export interface ObsState {
  scenes: ObsScene[];
  program: string;
  preview: string;
  studio_mode: boolean;
}
export interface CatalogItem {
  id: string;
  group: "scene" | "view" | "screen";
  title_de: string;
  title_en: string;
}
export interface SetupRow {
  item: string;
  group: CatalogItem["group"];
  title: string;
  scene_name: string;
  exists_in: string | null;
}

// The parts of /api/scenes/states and /api/tournament/matches the dock uses.
export interface SlotState {
  slot: number;
  name: string | null;
  status: string;
  lives?: { current: number | null; max: number };
  match_result?: "won" | "lost" | null;
  player_id?: number | null;
}
export interface SceneState {
  scene: { qualifying?: boolean };
  slots: SlotState[];
  matches?: { pair: number; match_id: string }[];
}
export interface MatchOption {
  match_id: string;
  round_name: string;
  players: { id: number; nickname: string }[];
  winner_id: number | null;
}

/** Slugs of the NestrisLTM scenes in the OBS scene that is live. */
export function liveSlugs(state: ObsState | null): string[] {
  const program = state?.scenes.find((s) => s.uuid === state.program);
  return (program?.items ?? []).filter((i) => i.id.startsWith("scene:")).map((i) => i.id.slice("scene:".length));
}

/** Nothing of NestrisLTM is in OBS yet: offer the setup first. */
export function needsSetup(state: ObsState | null): boolean {
  return state !== null && state.scenes.every((s) => s.items.length === 0);
}
