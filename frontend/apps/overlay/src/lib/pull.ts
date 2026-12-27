// Colours of the tug of war (element "lead_bar"): fixed per player, or by
// who is ahead right now.

export type PullMode = "good_bad" | "good_neutral";

export interface PullColors {
  lead?: string | null;
  behind?: string | null;
  neutral?: string | null;
}

export const NEUTRAL = "#7c7c7c"; // a grey of the NES palette

const HEX = /^#[0-9a-fA-F]{6}$/;
const pick = (value: string | null | undefined, standard: string): string => (value && HEX.test(value) ? value : standard);

/**
 * Colours of the left and right half; null = the fixed colours of the
 * players. ``diff`` > 0: player a leads; ``flip``: player a stands on the right.
 */
export function pullColors(
  mode: unknown,
  diff: number,
  flip: boolean,
  own: PullColors = {},
): { left: string; right: string } | null {
  if (mode !== "good_bad" && mode !== "good_neutral") return null;
  const neutral = pick(own.neutral, NEUTRAL);
  if (diff === 0) return { left: neutral, right: neutral };
  const lead = pick(own.lead, "var(--good)");
  const behind = mode === "good_neutral" ? neutral : pick(own.behind, "var(--bad)");
  return diff > 0 !== flip ? { left: lead, right: behind } : { left: behind, right: lead };
}
