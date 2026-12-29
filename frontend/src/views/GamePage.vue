<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import GameInfoCard from "../components/GameInfoCard.vue";
import InfoStatTiles from "../components/Misc/InfoStatTiles.vue";
import TopPlayersCard from "../components/Users/TopPlayersCard.vue";
import TopPlatformsList from "../components/Platforms/TopPlatformsList.vue";
import ChildGamesCard from "../components/Games/ChildGamesCard.vue";
import DateRangerPicker from "../components/Misc/DateRangerPicker.vue";
import DiscordAvatar from "../components/DiscordAvatar.vue";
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
// visitors don't see who played, so no top players for them
const { authenticatedUser, loadingAuthenticatedUser } = useAuthenticatedUser();
// the navbar toggle: the heatmap, charts and top lists can be only the user's own
const { me } = useOnlyMe();
const game = ref<GameWithStats>();
// stats including all child games, only fetched for games with children
const familyStats = ref<GameWithStats["stats"]>();
// the whole page includes the child games
const withChildren = computed(() => (game.value?.children_ids.length ?? 0) > 0);
// the user's own numbers, for the header on Me and to know if they've played it
const myStats = ref<GameWithStats["stats"]>();
watch(
  [authenticatedUser, game],
  async () => {
    if (!authenticatedUser.value || !game.value || myStats.value) return;
    // nothing instead of a 404 when they haven't played it
    const found = await TimeplayedAPI.getGameStatsMany([game.value.id], {
      user: authenticatedUser.value.id,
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
const played = computed(() => !!myStats.value?.activity_count);
// games with children show the combined numbers
const headerStats = computed(() => {
  if (me.value) return myStats.value;
  return familyStats.value ?? game.value?.stats;
});
// date range for the top lists, set by their picker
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
  <!-- waits for the logged in user and their numbers, so the page doesn't change after a moment -->
  <template
    v-if="
      game &&
      headerStats &&
      !loadingAuthenticatedUser &&
      (!authenticatedUser || myStats)
    "
  >
    <div class="row g-4">
      <div class="col-12">
        <GameInfoCard :game="game" :stats="headerStats" :hideUsers="!!me" />
      </div>

      <!-- on Me the header already has these numbers -->
      <div v-if="authenticatedUser && myStats && played && !me" class="col-12">
        <div class="card border-primary">
          <h2
            class="card-header d-flex align-items-center gap-2 border-primary bg-primary-subtle"
          >
            <DiscordAvatar :user="authenticatedUser" :maxWidth="40" />
            Your stats
          </h2>
          <div class="card-body">
            <InfoStatTiles
              :stats="myStats"
              :counts="[{ label: 'Platforms', value: myStats.platform_count }]"
            />
          </div>
        </div>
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

      <div class="col-12">
        <!-- one card, the picker applies to everything in it -->
        <div class="card">
          <h2 class="card-header">Top lists</h2>
          <div class="card-body">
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
            <div v-if="topReady || !authenticatedUser" class="row g-4">
              <div v-if="authenticatedUser && !me" class="col-lg">
                <TopPlayersCard
                  :game="game"
                  :includeChildren="withChildren"
                  :compact="true"
                  :after="topAfter"
                  :before="topBefore"
                  :limit="10"
                />
              </div>
              <div class="col-lg">
                <TopPlatformsList
                  :user="me"
                  :game="game"
                  :includeChildren="withChildren"
                  :after="topAfter"
                  :before="topBefore"
                  :limit="10"
                />
              </div>
            </div>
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
