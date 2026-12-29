<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { GameWithStats, Platform, User } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import CroppedCover from "./CroppedCover.vue";
import GameName from "./GameName.vue";
import PlaytimeCell from "../Misc/PlaytimeCell.vue";
import ExpandToggle from "../Misc/ExpandToggle.vue";
import ChildGamesRows from "./ChildGamesRows.vue";
import { playedFamilyRow } from "../../utils.family";

// compact ranked list of the most played games in a date range, one section of the "most played" cards
const props = withDefaults(
  defineProps<{
    platform?: Platform;
    /** with platform: also its child platforms */
    includeChildPlatforms?: boolean;
    user?: User;
    /** only games with names matching this */
    search?: string;
    after?: Date;
    before?: Date;
    limit?: number;
    /** playtime on bars, for when there's room */
    bars?: boolean;
  }>(),
  { limit: 10 },
);

const games = ref<GameWithStats[]>([]);
const loading = ref(true);
// child games are counted in their parent.
// not when searching, the game searched for could be a child
const grouped = computed(() => !props.search);
const expanded = ref(new Set<number>());
// games with more than themselves played, the rest have no arrow
const expandable = ref(new Set<number>());
let latest = 0;
// what the bars are compared to
const mostSeconds = computed(() =>
  props.bars ? games.value[0]?.stats.seconds : undefined,
);

const filters = computed(() => ({
  platform: props.platform?.id,
  include_child_platforms: props.includeChildPlatforms,
  user: props.user?.id,
  after: props.after?.getTime(),
  before: props.before?.getTime(),
}));

function setExpanded(id: number, value: boolean) {
  if (value) {
    expanded.value.add(id);
  } else {
    expanded.value.delete(id);
  }
}

watch(
  () => [filters.value, props.search, grouped.value],
  async () => {
    const request = ++latest;
    loading.value = true;
    const data = await TimeplayedAPI.getGamesStats({
      ...filters.value,
      search: props.search || undefined,
      include_children: grouped.value,
      limit: props.limit,
      sort: "playtime",
      order: "desc",
    });
    if (request !== latest) return; // a newer range was picked meanwhile
    let rows = data.map((game) => ({
      game,
      expandable: game.children_ids.length > 0,
    }));
    if (grouped.value) {
      // a failed check keeps the combined row as it is
      rows = await Promise.all(
        rows.map((row) =>
          playedFamilyRow(row.game, filters.value).catch(() => row),
        ),
      );
      if (request !== latest) return;
    }
    games.value = rows.map((r) => r.game);
    expandable.value = new Set(
      rows.filter((r) => r.expandable).map((r) => r.game.id),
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
    <p v-else-if="!games.length" class="text-body-secondary text-center mb-0">
      {{ search ? "No matches" : "Nothing played" }}
    </p>
    <table v-else class="table table-sm table-hover align-middle mb-0">
      <tbody>
        <template v-for="(game, i) in games" :key="game.id">
          <tr>
            <td class="text-body-secondary" style="width: 1%">{{ i + 1 }}</td>
            <!-- same height as the rows of the other top lists -->
            <td style="height: 50px">
              <div class="d-flex align-items-center gap-2">
                <template v-if="grouped">
                  <ExpandToggle
                    v-if="expandable.has(game.id)"
                    :modelValue="expanded.has(game.id)"
                    @update:modelValue="(value) => setExpanded(game.id, value)"
                  />
                  <!-- same width as the button, so covers line up -->
                  <span v-else class="flex-shrink-0" style="width: 1em"></span>
                </template>
                <CroppedCover
                  thumbnail
                  :gameId="game.id"
                  class="flex-shrink-0"
                  :class="{ 'opacity-50': expanded.has(game.id) }"
                  style="width: 28px"
                />
                <a
                  :href="`/game/${game.id}`"
                  class="link-underline link-underline-opacity-0 text-break"
                  :class="{ 'opacity-50': expanded.has(game.id) }"
                  ><GameName :game="game"
                /></a>
              </div>
            </td>
            <PlaytimeCell
              :seconds="game.stats.seconds"
              :mostSeconds="mostSeconds"
              :faded="expanded.has(game.id)"
            />
          </tr>
          <ChildGamesRows
            v-if="expanded.has(game.id)"
            :parent="game"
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
