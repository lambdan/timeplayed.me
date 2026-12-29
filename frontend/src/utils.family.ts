import type { GameWithStats, PlatformWithStats } from "./api.models";
import { TimeplayedAPI } from "./api.client";

/** games and platforms can have children, whose playtime is counted in them */
export type FamilyKind = "games" | "platforms";
export type FamilyRow = GameWithStats | PlatformWithStats;

export type FamilyFilters = {
  user?: number;
  /** for platforms */
  game?: number;
  include_children?: boolean;
  /** for games */
  platform?: number;
  include_child_platforms?: boolean;
  after?: number;
  before?: number;
};

/** the stats of some games or platforms. withChildren: with all their children counted in them */
export function familyStats<T extends FamilyRow>(
  kind: FamilyKind,
  ids: number[],
  filters: FamilyFilters,
  withChildren = false,
): Promise<T[]> {
  if (kind === "games") {
    return TimeplayedAPI.getGameStatsMany(ids, {
      ...filters,
      include_children: withChildren,
    }) as Promise<T[]>;
  }
  return TimeplayedAPI.getPlatformStatsMany(ids, {
    ...filters,
    include_child_platforms: withChildren,
  }) as Promise<T[]>;
}

/**
 * How a combined game or platform (it and its children) is shown in a list of what was
 * played, with the list's filters:
 * - all of it from one child (like only the Switch 2 Edition): that child instead
 * - all of it from itself: itself, with nothing to expand
 * - otherwise itself, expandable into the parts that were played
 */
async function playedFamilyRow<T extends FamilyRow>(
  kind: FamilyKind,
  row: T,
  filters: FamilyFilters,
): Promise<{ row: T; expandable: boolean }> {
  if (row.children_ids.length === 0) return { row, expandable: false };
  const [own, children] = await Promise.all([
    // the list endpoint, the single one says 404 when nothing matches the filters
    familyStats<T>(kind, [row.id], filters),
    familyStats<T>(kind, row.children_ids, filters, true),
  ]);
  const ownSeconds = own[0]?.stats.seconds ?? 0;
  const played = children.filter((c) => c.stats.seconds > 0);
  if (ownSeconds === 0 && played.length === 1) {
    return playedFamilyRow(kind, played[0]!, filters);
  }
  return { row, expandable: played.length > 0 };
}

/** for a whole list, see playedFamilyRow. A failed check keeps the combined row as it is */
export function playedFamilyRows<T extends FamilyRow>(
  kind: FamilyKind,
  rows: T[],
  filters: FamilyFilters,
) {
  return Promise.all(
    rows.map((row) =>
      playedFamilyRow(kind, row, filters).catch(() => ({
        row,
        expandable: row.children_ids.length > 0,
      })),
    ),
  );
}
