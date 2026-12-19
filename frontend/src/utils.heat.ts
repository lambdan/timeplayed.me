/**
 * "Heat" colors for amounts of playtime, used by the recap heatmaps and activity rows
 * so a long session looks the same everywhere.
 */

/**
 * 0 = nothing played, then pale yellow to deep red, all bright enough to stand out from
 * the empty gray
 */
export const HEAT_COLORS = [
  "var(--bs-secondary-bg)",
  "#fde68a",
  "#fcd34d",
  "#fbbf24",
  "#f59e0b",
  "#f97316",
  "#ea580c",
  "#dc2626",
  "#b91c1c",
];

/** hours thresholds, a duration gets the last one it reaches */
const LEVELS = [0, 0.5, 1, 2, 3, 4, 6, 8];

/** index into HEAT_COLORS for an amount of seconds */
export function heatLevel(seconds: number): number {
  if (seconds <= 0) return 0;
  return LEVELS.filter((l) => seconds / 3600 >= l).length;
}

/**
 * index into HEAT_COLORS for an amount of seconds, scaled to the busiest days (top) of
 * what's shown, so a game everyone plays every day doesn't end up all red
 */
export function relativeHeatLevel(seconds: number, top: number): number {
  if (seconds <= 0) return 0;
  const steps = HEAT_COLORS.length - 1;
  return Math.min(steps, Math.max(1, Math.ceil((seconds / top) * steps)));
}

/** a high percentile of the played days, so one marathon day doesn't wash out the rest */
export function busiestDays(seconds: number[]): number {
  const played = seconds.filter((s) => s > 0).sort((a, b) => a - b);
  if (played.length === 0) return 1;
  return played[Math.floor((played.length - 1) * 0.95)];
}

/** background + readable text color, for badges */
export function heatBadgeStyle(seconds: number) {
  const level = heatLevel(seconds);
  // dark text on the yellows, white on the oranges and reds
  let color = level >= 5 ? "#fff" : "#212529";
  // the empty gray follows the theme, so its text has to as well
  if (level === 0) color = "var(--bs-body-color)";
  return {
    background: HEAT_COLORS[level],
    color,
  };
}
