<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import type { Activity, User, UserPlaying } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import { sleep } from "../utils";
import CalendarBasic from "./CalendarBasic.vue";
import ActivityRow from "./ActivityRow.vue";
import PlayingNowRows from "./Users/PlayingNowRows.vue";

// what a user is playing and their latest activities, kept up to date. ActivityTable has all of them
const props = defineProps<{
  user: User;
  limit: number;
}>();

const REFRESH_MS = 5000;
// the spinner would only flash otherwise
const SPINNER_MS = 500;

const activities = ref<Activity[]>();
const playing = ref<UserPlaying[]>([]);
const fetching = ref(false);

async function refresh() {
  fetching.value = true;
  try {
    // set together, so a game that just ended moves from one to the other
    [playing.value, activities.value] = await Promise.all([
      TimeplayedAPI.getUserPlaying(props.user.id),
      TimeplayedAPI.getActivities({
        user: props.user.id,
        limit: props.limit,
        // only works on their own list
        include_hidden: true,
      }),
    ]);
  } catch (e) {
    // keeps the ones it has, and tries again next time
    console.error("Loading activities failed", e);
  }
  await sleep(SPINNER_MS);
  fetching.value = false;
}

// stops the refresh loop
let unmounted = false;
onUnmounted(() => {
  unmounted = true;
});

onMounted(async () => {
  while (!unmounted) {
    await refresh();
    await sleep(REFRESH_MS);
  }
});
</script>

<template>
  <div class="card">
    <h2 class="card-header d-flex align-items-center gap-3">
      <span class="me-auto">Activity</span>
      <span
        v-if="fetching"
        class="spinner-border spinner-border-sm"
        role="status"
        aria-hidden="true"
      ></span>
    </h2>
    <div class="card-body px-2 px-md-3">
      <p
        v-if="activities?.length === 0 && !playing.length"
        class="text-center text-body-secondary mb-0"
      >
        Nothing played
      </p>
      <table
        v-else
        class="table table-sm table-hover table-responsive align-middle mb-0"
      >
        <tbody>
          <PlayingNowRows :playing="playing" />
          <ActivityRow v-for="a in activities" :key="a.id" :activity="a">
            <!-- muted, the badges are the main thing. shorter on phones -->
            <CalendarBasic
              class="d-none d-md-inline text-body-secondary"
              :date="a.ended"
            />
            <CalendarBasic
              class="d-md-none text-body-secondary"
              :date="a.ended"
              :short="true"
            />
          </ActivityRow>
        </tbody>
      </table>
    </div>
    <div class="card-footer text-end">
      <a :href="`/user/${user.id}/activities`">All activities</a>
    </div>
  </div>
</template>
