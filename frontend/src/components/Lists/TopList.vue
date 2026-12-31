<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { Game, Platform, User } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import PlaytimeCell from "../Misc/PlaytimeCell.vue";
import ChildRows from "./ChildRows.vue";
import FamilyRowName from "./FamilyRowName.vue";
import { useExpanded } from "../../composables/useExpanded";
import {
  playedFamilyRows,
  type FamilyFilters,
  type FamilyKind,
  type FamilyRow,
} from "../../utils.family";

// compact ranked list of the most played games or platforms in a date range.
// TopPlayersList is the same for players
const props = withDefaults(
  defineProps<{
    kind: FamilyKind;
    /** for platforms: only playtime of this game */
    game?: Game;
    /** with game: also its child games */
    includeChildren?: boolean;
    /** for games: only playtime on this platform */
    platform?: Platform;
    /** with platform: also its child platforms */
    includeChildPlatforms?: boolean;
    user?: User;
    /** only the ones with names matching this */
    search?: string;
    after?: Date;
    before?: Date;
    limit?: number;
    /** playtime on bars, for when there's room */
    bars?: boolean;
  }>(),
  { limit: 10 },
);

const rows = ref<FamilyRow[]>([]);
const loading = ref(true);
// children are counted in their parent.
// not when searching, what's searched for could be a child
const grouped = computed(() => !props.search);
const { expanded, setExpanded } = useExpanded();
// the ones with more than themselves played, the rest have no arrow
const expandable = ref(new Set<number>());
let latest = 0;
// what the bars are compared to
const mostSeconds = computed(() =>
  props.bars ? rows.value[0]?.stats.seconds : undefined,
);

const filters = computed<FamilyFilters>(() => {
  const shared = {
    user: props.user?.id,
    after: props.after?.getTime(),
    before: props.before?.getTime(),
  };
  if (props.kind === "games") {
    return {
      ...shared,
      platform: props.platform?.id,
      include_child_platforms: props.includeChildPlatforms,
    };
  }
  return {
    ...shared,
    game: props.game?.id,
    include_children: props.includeChildren,
  };
});

async function fetchRows(): Promise<FamilyRow[]> {
  const query = {
    ...filters.value,
    search: props.search || undefined,
    limit: props.limit,
    sort: "playtime" as const,
    order: "desc" as const,
  };
  if (props.kind === "games") {
    const games = await TimeplayedAPI.getGamesStats({
      ...query,
      include_children: grouped.value,
    });
    // unplayed ones can be searched for
    return props.search ? games : games.filter((g) => g.stats.seconds > 0);
  }
  const platforms = await TimeplayedAPI.getPlatformsStats({
    ...query,
    include_child_platforms: grouped.value,
  });
  // the ones without playtime in the range still come back
  return platforms.filter((p) => p.stats.seconds > 0);
}

watch(
  () => [filters.value, props.search],
  async () => {
    const request = ++latest;
    loading.value = true;
    const fetched = await fetchRows();
    if (request !== latest) return; // a newer range was picked meanwhile
    let shown = fetched.map((row) => ({ row, expandable: false }));
    if (grouped.value) {
      shown = await playedFamilyRows(props.kind, fetched, filters.value);
      if (request !== latest) return;
    }
    rows.value = shown.map((s) => s.row);
    expandable.value = new Set(
      shown.filter((s) => s.expandable).map((s) => s.row.id),
    );
    // the open child rows were for the old filters
    expanded.value.clear();
    loading.value = false;
  },
  { immediate: true },
);
</script>

<template>
  <div>
    <div v-if="loading" class="text-center">
      <div class="spinner-border spinner-border-sm" role="status"></div>
    </div>
    <p v-else-if="!rows.length" class="text-body-secondary text-center mb-0">
      {{ search ? "No matches" : "Nothing played" }}
    </p>
    <table v-else class="table table-sm table-hover align-middle mb-0">
      <tbody>
        <template v-for="(row, i) in rows" :key="row.id">
          <tr>
            <td class="text-body-secondary" style="width: 1%">{{ i + 1 }}</td>
            <!-- same height as the rows of TopPlayersList -->
            <td style="height: 50px">
              <FamilyRowName
                :kind="kind"
                :row="row"
                :flat="!grouped"
                :expandable="expandable.has(row.id)"
                :expanded="expanded.has(row.id)"
                @update:expanded="(value) => setExpanded(row.id, value)"
              />
            </td>
            <PlaytimeCell
              :seconds="row.stats.seconds"
              :mostSeconds="mostSeconds"
              :faded="expanded.has(row.id)"
            />
          </tr>
          <ChildRows
            v-if="expanded.has(row.id)"
            :kind="kind"
            :parent="row"
            :depth="1"
            :filters="filters"
            :compact="true"
            :mostSeconds="mostSeconds"
          />
        </template>
      </tbody>
    </table>
  </div>
</template>
