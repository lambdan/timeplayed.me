<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import type { Activity, Game, Platform, User } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import DateRangerPicker from "./Misc/DateRangerPicker.vue";
import CalendarBasic from "./CalendarBasic.vue";
import ActivityRow from "./ActivityRow.vue";
import PlayingNowRows from "./PlayingNowRows.vue";

const props = withDefaults(
  defineProps<{
    title?: string;
    user?: User;
    game?: Game;
    /** with game: also its child games */
    includeChildren?: boolean;
    platform?: Platform;
    /** with platform: also its child platforms */
    includeChildPlatforms?: boolean;
    limit?: number;
    /** show a link to the user's profile instead of the load more button */
    linkProfile?: boolean;
    showExpand?: boolean;
    showDateRange?: boolean;
    /** what's being played right now at the top (only filtered by user) */
    showPlaying?: boolean;
  }>(),
  {
    title: "Activity",
    showExpand: false,
    user: undefined,
    game: undefined,
    platform: undefined,
  },
);

const fetching = ref(false);
const playingRows = ref<InstanceType<typeof PlayingNowRows>>();
const FAKE_SLEEP = 500;

const activities = ref<Activity[]>([]);
const loading = ref(false);
const hasMore = ref(true);

const _before = ref<Date | undefined>();
const _after = ref<Date | undefined>();

const total = ref(0);
const seen = ref(new Set<number>());

async function fetchActivities(limit?: number) {
  loading.value = true;
  fetching.value = true;
  const data = await TimeplayedAPI.getActivities({
    limit,
    offset: activities.value.length,
    game: props.game ? props.game.id : undefined,
    include_children: props.includeChildren,
    user: props.user ? props.user.id : undefined,
    // only works on their own list
    include_hidden: !!props.user,
    platform: props.platform ? props.platform.id : undefined,
    include_child_platforms: props.includeChildPlatforms,
    before: _before.value ? _before.value.getTime() : Date.now(),
    after: _after.value ? _after.value.getTime() : undefined,
  });

  const newActivities = data.map((activity: any) => ({
    ...activity,
    createdAt: new Date(activity.timestamp),
  }));
  activities.value.push(...newActivities);
  // fewer than we asked for (the api gives 100 without a limit) means that was the last of them
  hasMore.value = data.length >= (limit ?? 100);
  loading.value = false;
  sortByRecent();

  await new Promise((resolve) => setTimeout(resolve, FAKE_SLEEP));
  fetching.value = false;
}

async function autoRefresh() {
  for (const a of activities.value) {
    seen.value.add(a.id);
  }
  let lastCheck = Date.now();
  while (!unmounted) {
    await new Promise((resolve) => setTimeout(resolve, 5000));
    if (unmounted) return;
    fetching.value = true;
    const data = await TimeplayedAPI.getActivities({
      offset: 0,
      game: props.game ? props.game.id : undefined,
      include_children: props.includeChildren,
      user: props.user ? props.user.id : undefined,
      // only works on their own list
      include_hidden: !!props.user,
      platform: props.platform ? props.platform.id : undefined,
      include_child_platforms: props.includeChildPlatforms,
      after: lastCheck,
      order: "desc",
    });
    for (const activity of data) {
      if (seen.value.has(activity.id)) {
        continue;
      }
      activities.value.unshift({
        ...activity,
      });
      seen.value.add(activity.id);
    }
    total.value += data.length;
    if (data.length) {
      // a session that ended is stored now, so it's not playing anymore
      playingRows.value?.load();
    }
    lastCheck = Date.now();
    sortByRecent();
    await new Promise((resolve) => setTimeout(resolve, FAKE_SLEEP));
    fetching.value = false;
  }
}

function sortByRecent() {
  activities.value.sort((a, b) => b.timestamp - a.timestamp);
}

function loadMore() {
  fetchActivities();
}

// stops the auto refresh loop
let unmounted = false;
onUnmounted(() => {
  unmounted = true;
});

onMounted(async () => {
  await fetchActivities(props.limit);
  autoRefresh();
});
</script>

<template>
  <div class="card">
    <h2 class="card-header d-flex align-items-center gap-3">
      <span class="me-auto">{{ title }}</span>
      <span
        v-if="fetching"
        class="spinner-border spinner-border-sm"
        role="status"
        aria-hidden="true"
      ></span>
      <a v-if="linkProfile && user" :href="`/user/${user.id}`" class="fs-6"
        >Show all</a
      >
    </h2>
    <div class="card-body px-2 px-md-3">
      <DateRangerPicker
        v-if="props.showDateRange"
        class="mb-2"
        @updated:both="
          ({ before, after }) => {
            _before = before;
            _after = after;
            activities.length = 0;
            fetchActivities(props.limit);
          }
        "
        :relative-days="7"
      />

      <!-- columns that would just repeat the page (like the game on a game page) are left out -->
      <table class="table table-sm table-hover table-responsive align-middle">
        <tbody v-if="showPlaying">
          <PlayingNowRows ref="playingRows" :user="user" />
        </tbody>
        <tbody
          :class="{ 'table-group-divider': showPlaying && playingRows?.count }"
        >
          <ActivityRow
            v-for="a in activities"
            :key="a.id"
            :activity="a"
            :showUser="!user"
            :showGame="!game || includeChildren"
            :showPlatform="!platform || includeChildPlatforms"
          >
            <!-- muted, the badges are the main thing. shorter on phones -->
            <CalendarBasic
              class="d-none d-md-inline text-body-secondary"
              :date="new Date(a.timestamp)"
              :showIcon="false"
            />
            <CalendarBasic
              class="d-md-none text-body-secondary"
              :date="new Date(a.timestamp)"
              :short="true"
              :showIcon="false"
            />
          </ActivityRow>
        </tbody>
      </table>

      <div v-if="!linkProfile" class="text-center my-2">
        <button v-if="loading" class="btn btn-primary" type="button" disabled>
          <span
            class="spinner-grow spinner-grow-sm"
            role="status"
            aria-hidden="true"
          ></span>
          Loading...
        </button>
        <button
          v-else-if="hasMore"
          class="btn btn-primary"
          :disabled="loading"
          @click="loadMore"
        >
          Load More
        </button>
        <br />
        <small class="text-muted mt-2">
          {{ activities.length }} activities loaded
        </small>
      </div>
    </div>
  </div>
</template>
