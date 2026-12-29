<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import RecentActivityCard from "../components/RecentActivityCard.vue";
import { useRoute } from "vue-router";
import GameInfoCard from "../components/GameInfoCard.vue";
import TopPlayersCard from "../components/Users/TopPlayersCard.vue";
import TopPlatformsList from "../components/Platforms/TopPlatformsList.vue";
import ChildGamesCard from "../components/Games/ChildGamesCard.vue";
import DateRangerPicker from "../components/Misc/DateRangerPicker.vue";
import PlaytimeCharts from "../components/Charts/PlaytimeCharts.vue";
import PlaytimeHeatmap from "../components/Charts/PlaytimeHeatmap.vue";
import type { GameWithStats } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import { usePageTitle } from "../composables/usePageTitle";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import { useOnlyMe } from "../composables/useOnlyMe";
import { themeColor } from "../pageTheme";
import { usePageColors } from "../composables/usePageColors";

const route = useRoute();
const setTitle = usePageTitle();
// visitors don't see who played, so no activity and top players for them
const { authenticatedUser, loadingAuthenticatedUser } = useAuthenticatedUser();
// the navbar toggle: the activity, heatmap, charts and top lists can be only the user's own
const { me } = useOnlyMe();
const game = ref<GameWithStats>();
// stats including all child games, only fetched for games with children
const familyStats = ref<GameWithStats["stats"]>();
// the whole page includes the child games
const withChildren = computed(() => (game.value?.children_ids.length ?? 0) > 0);
// on Me the header shows the user's own numbers
const myStats = ref<GameWithStats["stats"]>();
watch(
  [me, game],
  async () => {
    if (!me.value || !game.value || myStats.value) return;
    // nothing instead of a 404 when they haven't played it
    const found = await TimeplayedAPI.getGameStatsMany([game.value.id], {
      user: me.value.id,
      include_children: withChildren.value,
    });
    myStats.value = found[0]?.stats ?? {
      seconds: 0,
      activity_count: 0,
      user_count: 0,
      platform_count: 0,
      first_activity: null,
      last_activity: null,
    };
  },
  { immediate: true },
);
// games with children show the combined numbers
const headerStats = computed(() => {
  if (me.value) return myStats.value;
  return familyStats.value ?? game.value?.stats;
});
// date range for the top lists next to recent activity, set by their picker
const topAfter = ref<Date>();
const topBefore = ref<Date>();
// the breakdown is only shown when there's something to compare
const breakdownRows = ref(0);
// lists wait for the pickers first range
const topReady = ref(false);

// the game's colors, the default ones if it has none (never the site's)
usePageColors(() => {
  if (!game.value) return undefined;
  return {
    primary: themeColor(game.value.color_primary),
    secondary: themeColor(game.value.color_secondary),
  };
});

onMounted(async () => {
  const gameId = route.params.id as string;
  const loaded = await TimeplayedAPI.getGameStats(+gameId);
  // before showing the page, so the numbers don't change after a moment
  if (loaded.children_ids.length > 0) {
    const family = await TimeplayedAPI.getGameStats(+gameId, {
      include_children: true,
    });
    familyStats.value = family.stats;
  }
  game.value = loaded;

  if (game.value?.name) {
    let title = game.value.name;
    if (game.value.release_year) {
      title += ` (${game.value.release_year})`;
    }
    setTitle(`${title} playtime`);
  }
});
</script>

<template>
  <!-- waits for the logged in user, the lists may only want their own -->
  <template v-if="game && headerStats && !loadingAuthenticatedUser">
    <div class="row g-4">
      <div class="col-12">
        <GameInfoCard :game="game" :stats="headerStats" :hideUsers="!!me" />
      </div>

      <div class="col-12">
        <PlaytimeHeatmap
          :key="me?.id"
          :user="me"
          :game="game"
          :includeChildren="withChildren"
        />
      </div>

      <div v-if="withChildren" v-show="breakdownRows > 1" class="col-12">
        <ChildGamesCard
          :key="me?.id"
          :game="game"
          :user="me"
          @loaded="(rows) => (breakdownRows = rows)"
        />
      </div>

      <!-- recent activity, and who played it the most next to it -->
      <div v-if="authenticatedUser" class="col-lg-8">
        <RecentActivityCard
          :key="me?.id"
          :user="me"
          :game="game"
          :includeChildren="withChildren"
          :limit="10"
        />
      </div>
      <div :class="authenticatedUser ? 'col-lg-4' : 'col-12'">
        <!-- one card, the picker applies to everything in it -->
        <div class="card">
          <h2 class="card-header">Top lists</h2>
          <div class="card-body d-flex flex-column gap-4">
            <!-- visitors only get all time -->
            <DateRangerPicker
              v-if="authenticatedUser"
              storageKey="top"
              :relativeMillis="-1"
              @updated:both="
                ({ before, after }) => {
                  topBefore = before;
                  topAfter = after;
                  topReady = true;
                }
              "
            />
            <template v-if="topReady || !authenticatedUser">
              <TopPlayersCard
                v-if="authenticatedUser && !me"
                :game="game"
                :includeChildren="withChildren"
                :compact="true"
                :after="topAfter"
                :before="topBefore"
                :limit="10"
              />
              <TopPlatformsList
                :user="me"
                :game="game"
                :includeChildren="withChildren"
                :after="topAfter"
                :before="topBefore"
                :limit="10"
              />
            </template>
          </div>
        </div>
      </div>
      <div class="col-12">
        <PlaytimeCharts
          :key="me?.id"
          :user="me"
          :game="game"
          :includeChildren="withChildren"
        />
      </div>
    </div>
  </template>
</template>
