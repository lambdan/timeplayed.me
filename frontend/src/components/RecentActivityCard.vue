<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import type { Activity, Game, Platform, User } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import DateRangerPicker from "./Misc/DateRangerPicker.vue";
import CalendarBasic from "./CalendarBasic.vue";
import ActivityRow from "./ActivityRow.vue";

const props = withDefaults(
  defineProps<{
    title?: string;
    user: User;
    game?: Game;
    /** with game: also its child games */
    includeChildren?: boolean;
    platform?: Platform;
    /** with platform: also its child platforms */
    includeChildPlatforms?: boolean;
    limit?: number;
    /** the whole list with a date range, instead of the latest with a link to all */
    showDateRange?: boolean;
  }>(),
  {
    title: "Activity",
    game: undefined,
    platform: undefined,
  },
);

const fetching = ref(false);
const FAKE_SLEEP = 500;

const activities = ref<Activity[]>([]);
const loading = ref(false);
const hasMore = ref(true);

const _before = ref<Date | undefined>();
const _after = ref<Date | undefined>();

const total = ref(0);
// to ignore answers from before the range changed
let latest = 0;

async function fetchActivities(limit?: number) {
  const request = ++latest;
  loading.value = true;
  fetching.value = true;
  const data = await TimeplayedAPI.getActivities({
    limit,
    offset: activities.value.length,
    game: props.game ? props.game.id : undefined,
    include_children: props.includeChildren,
    user: props.user.id,
    // only works on their own list
    include_hidden: true,
    platform: props.platform ? props.platform.id : undefined,
    include_child_platforms: props.includeChildPlatforms,
    before: _before.value ? _before.value.getTime() : Date.now(),
    after: _after.value ? _after.value.getTime() : undefined,
  });
  if (request !== latest) return;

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
  let lastCheck = Date.now();
  while (!unmounted) {
    await new Promise((resolve) => setTimeout(resolve, 5000));
    if (unmounted) return;
    fetching.value = true;
    const data = await TimeplayedAPI.getActivities({
      offset: 0,
      game: props.game ? props.game.id : undefined,
      include_children: props.includeChildren,
      user: props.user.id,
      // only works on their own list
      include_hidden: true,
      platform: props.platform ? props.platform.id : undefined,
      include_child_platforms: props.includeChildPlatforms,
      after: lastCheck,
      order: "desc",
    });
    for (const activity of data) {
      const known = activities.value.some((a) => a.id === activity.id);
      const afterRange =
        _before.value && activity.timestamp > _before.value.getTime();
      if (known || afterRange) continue;
      activities.value.unshift({
        ...activity,
      });
    }
    total.value += data.length;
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
  // with a date range, the picker's first range loads them
  if (!props.showDateRange) await fetchActivities(props.limit);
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
        :toggleable="true"
        :preset="-1"
      />

      <table class="table table-sm table-hover table-responsive align-middle">
        <tbody>
          <ActivityRow v-for="a in activities" :key="a.id" :activity="a">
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

      <div class="text-center my-2">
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
        <small class="d-block text-muted mt-2">
          {{ activities.length }} activities loaded
        </small>
      </div>
    </div>
    <div v-if="!showDateRange" class="card-footer text-end">
      <a :href="`/user/${user.id}/activities`">All activities</a>
    </div>
  </div>
</template>
