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

/** Address of the first NestrisLTM scene in the OBS scene that is live.
 *  OBS knows scenes by their fixed key, not by the address. */
export function liveSlug(state: ObsState | null, scenes: { slug: string; obs_key: string }[]): string | null {
  const program = state?.scenes.find((s) => s.uuid === state.program);
  for (const { id } of program?.items ?? []) {
    const scene = scenes.find((s) => id === `scene:${s.obs_key}`);
    if (scene) return scene.slug;
  }
  return null;
}

/** Nothing of NestrisLTM is in OBS yet: offer the setup first. */
export function needsSetup(state: ObsState | null): boolean {
  return state !== null && state.scenes.every((s) => s.items.length === 0);
}
