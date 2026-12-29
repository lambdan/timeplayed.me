<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import type { Platform, PlatformWithStats } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import AdminEditLink from "../components/Misc/AdminEditLink.vue";
import InfoStatTiles from "../components/Misc/InfoStatTiles.vue";
import { platformIcon } from "../platformStyle";
import { themeColor } from "../pageTheme";
import { usePageColors } from "../composables/usePageColors";
import TopGamesList from "../components/Games/TopGamesList.vue";
import TopPlayersCard from "../components/Users/TopPlayersCard.vue";
import RecentActivityCard from "../components/RecentActivityCard.vue";
import DateRangerPicker from "../components/Misc/DateRangerPicker.vue";
import PlaytimeCharts from "../components/Charts/PlaytimeCharts.vue";
import PlaytimeHeatmap from "../components/Charts/PlaytimeHeatmap.vue";
import ChildPlatformsCard from "../components/Platforms/ChildPlatformsCard.vue";
import { usePageTitle } from "../composables/usePageTitle";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import { useOnlyMe } from "../composables/useOnlyMe";

const route = useRoute();
const setTitle = usePageTitle();
// visitors don't see who played, so no activity and top players for them
const { authenticatedUser, loadingAuthenticatedUser } = useAuthenticatedUser();
// the navbar toggle: the activity, heatmap, charts and top lists can be only the user's own
const { me } = useOnlyMe();
const platform = ref<PlatformWithStats>();
// stats including all child platforms, only fetched for platforms with children
const familyStats = ref<PlatformWithStats["stats"]>();
const parent = ref<Platform>();
// the whole page includes the child platforms
const withChildren = computed(
  () => (platform.value?.children_ids.length ?? 0) > 0,
);
// on Me the header shows the user's own numbers
const myStats = ref<PlatformWithStats["stats"]>();
watch(
  [me, platform],
  async () => {
    if (!me.value || !platform.value || myStats.value) return;
    // nothing instead of a 404 when they haven't played on it
    const found = await TimeplayedAPI.getPlatformStatsMany(
      [platform.value.id],
      { user: me.value.id, include_child_platforms: withChildren.value },
    );
    myStats.value = found[0]?.stats ?? {
      seconds: 0,
      activity_count: 0,
      user_count: 0,
      game_count: 0,
      first_activity: null,
      last_activity: null,
    };
  },
  { immediate: true },
);
// platforms with children show the combined numbers
const stats = computed(() => {
  if (me.value) return myStats.value;
  return familyStats.value ?? platform.value?.stats;
});
const counts = computed(() => {
  if (!stats.value) return [];
  const games = { label: "Games", value: stats.value.game_count };
  if (me.value) return [games];
  return [games, { label: "Users", value: stats.value.user_count }];
});
// date range for the top lists next to recent activity, set by their picker
const topAfter = ref<Date>();
const topBefore = ref<Date>();
// the breakdown is only shown when there's something to compare
const breakdownRows = ref(0);
// lists wait for the pickers first range
const topReady = ref(false);
// the platform's colors, the default ones if it has none (never the site's)
usePageColors(() => {
  if (!platform.value) return undefined;
  return {
    primary: themeColor(platform.value.color_primary),
    secondary: themeColor(platform.value.color_secondary),
  };
});

onMounted(async () => {
  const platformId = parseInt(route.params.id as string);
  const loaded = await TimeplayedAPI.getPlatformStats(platformId);
  // before showing the page, so the numbers don't change after a moment
  if (loaded.children_ids.length > 0) {
    const family = await TimeplayedAPI.getPlatformStats(platformId, {
      include_child_platforms: true,
    });
    familyStats.value = family.stats;
  }
  if (loaded.parent_id) {
    parent.value = await TimeplayedAPI.getPlatform(loaded.parent_id);
  }
  platform.value = loaded;
  setTitle(`${platform.value.display_name} playtime`);
});
</script>

<template>
  <!-- also waits for the logged in user, the lists may only want their own -->
  <div
    v-if="!platform || !stats || loadingAuthenticatedUser"
    class="text-center"
  >
    <div class="spinner-border" role="status"></div>
  </div>

  <template v-else>
    <div class="row g-4">
      <div class="col-12">
        <div class="card">
          <h1 class="card-header d-flex align-items-center gap-2">
            <div class="me-auto">
              <i :class="['bi', platformIcon(platform)]"></i>
              {{ platform.display_name }}
              <span
                class="text-muted d-block"
                style="font-size: 0.5em"
                v-if="parent"
              >
                Counted in
                <a :href="'/platform/' + parent.id">{{
                  parent.display_name
                }}</a>
              </span>
            </div>
            <AdminEditLink tab="platforms" :id="platform.id" />
          </h1>
          <div class="card-body">
            <InfoStatTiles :stats="stats" :counts="counts" />
          </div>
        </div>
      </div>

      <div class="col-12">
        <PlaytimeHeatmap
          :key="me?.id"
          :user="me"
          :platform="platform"
          :includeChildPlatforms="withChildren"
        />
      </div>

      <div v-if="withChildren" v-show="breakdownRows > 1" class="col-12">
        <ChildPlatformsCard
          :key="me?.id"
          :platform="platform"
          :user="me"
          @loaded="(rows) => (breakdownRows = rows)"
        />
      </div>

      <!-- recent activity, and what's played the most on it next to it -->
      <div v-if="authenticatedUser" class="col-lg-8">
        <RecentActivityCard
          :key="me?.id"
          :user="me"
          :platform="platform"
          :includeChildPlatforms="withChildren"
          :limit="20"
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
              <TopGamesList
                :user="me"
                :platform="platform"
                :includeChildPlatforms="withChildren"
                :after="topAfter"
                :before="topBefore"
                :limit="10"
              />
              <TopPlayersCard
                v-if="authenticatedUser && !me"
                :platform="platform"
                :includeChildPlatforms="withChildren"
                :compact="true"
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
          :platform="platform"
          :includeChildPlatforms="withChildren"
        />
      </div>
    </div>
  </template>
</template>
