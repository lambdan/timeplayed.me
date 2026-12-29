<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { GameWithStats, UserWithStats } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import {
  countPerMonth,
  monthLabel,
  monthsSince,
  totalOverTime,
  hoursPerMonth,
  hoursPerWeekday,
  toDays,
  WEEKDAYS,
  type DaySeconds,
} from "../utils.stats";
import StatsChart from "../components/Charts/StatsChart.vue";
import StatsNumbersCard from "../components/Stats/StatsNumbersCard.vue";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import { useOnlyMe } from "../composables/useOnlyMe";

const { loadingAuthenticatedUser } = useAuthenticatedUser();
// the navbar toggle: only the user's own playtime, without the per player numbers
const { me } = useOnlyMe();

const days = ref<DaySeconds[]>([]);
const users = ref<UserWithStats[]>([]);
const games = ref<GameWithStats[]>([]);
// each part of the page shows up as soon as its data is in, the user and game lists take the longest
const daysLoaded = ref(false);
const usersLoaded = ref(false);
const gamesLoaded = ref(false);

/** the list endpoints give at most 100 at a time */
async function everything<T>(
  page: (offset: number) => Promise<T[]>,
): Promise<T[]> {
  const out: T[] = [];
  while (true) {
    const data = await page(out.length);
    out.push(...data);
    if (data.length < 100) {
      return out;
    }
  }
}

// to ignore answers from before the toggle was switched
let latest = 0;

function load() {
  const request = ++latest;
  const user = me.value?.id;
  daysLoaded.value = false;
  usersLoaded.value = false;
  gamesLoaded.value = false;

  TimeplayedAPI.getChartsPlaytimeByDay({ user }).then((byDay) => {
    if (request !== latest) return;
    days.value = toDays(byDay);
    daysLoaded.value = true;
  });
  if (!user) {
    everything((offset) =>
      TimeplayedAPI.getUsersStats({ offset, limit: 100 }),
    ).then((u) => {
      if (request !== latest) return;
      users.value = u;
      usersLoaded.value = true;
    });
  }
  // with a user, their first activity is when they started playing it
  everything((offset) =>
    TimeplayedAPI.getGamesStats({
      offset,
      limit: 100,
      sort: "id",
      order: "asc",
      user,
    }),
  ).then((g) => {
    if (request !== latest) return;
    games.value = g;
    gamesLoaded.value = true;
  });
}

// waits for the logged in user, it may only want their own
watch(
  [me, loadingAuthenticatedUser],
  () => {
    if (!loadingAuthenticatedUser.value) load();
  },
  { immediate: true },
);

const months = computed(() => {
  if (days.value.length === 0) return [];
  return monthsSince(days.value[0].day);
});
const monthLabels = computed(() => months.value.map(monthLabel));

const monthHours = computed(() => hoursPerMonth(days.value, months.value));
const total = computed(() => totalOverTime(months.value, monthHours.value));

const firstActivities = (
  list: { stats: { first_activity?: number | null } }[],
) => list.map((x) => x.stats.first_activity).filter((ts): ts is number => !!ts);

const newPlayersPerMonth = computed(() => {
  const perMonth = countPerMonth(firstActivities(users.value));
  return months.value.map((m) => perMonth.get(m) ?? 0);
});

const newGamesPerMonth = computed(() => {
  const perMonth = countPerMonth(firstActivities(games.value));
  return months.value.map((m) => perMonth.get(m) ?? 0);
});

const weekdayHours = computed(() => hoursPerWeekday(days.value));
</script>

<template>
  <div class="row g-4">
    <div class="col-12">
      <!-- waits for the logged in user, like the charts -->
      <StatsNumbersCard
        v-if="!loadingAuthenticatedUser"
        title="Stats"
        heading="h1"
        :user="me"
        :days="daysLoaded ? days : undefined"
      />
    </div>

    <div class="col-12">
      <StatsChart
        title="Total playtime"
        :loading="!daysLoaded"
        kind="line"
        :labels="total.labels"
        :values="total.totals"
        unit="hours"
        :aspectRatio="4"
      />
    </div>

    <div class="col-lg-6">
      <StatsChart
        title="Playtime per month"
        :loading="!daysLoaded"
        :labels="monthLabels"
        :values="monthHours"
        unit="hours"
      />
    </div>
    <div class="col-lg-6">
      <StatsChart
        title="Playtime per weekday"
        :loading="!daysLoaded"
        :labels="WEEKDAYS"
        :values="weekdayHours"
        unit="hours"
      />
    </div>
    <div v-if="!me" class="col-lg-6">
      <StatsChart
        title="New players per month"
        :loading="!daysLoaded || !usersLoaded"
        :labels="monthLabels"
        :values="newPlayersPerMonth"
        unit="players"
        color="rgba(13, 110, 253, 0.8)"
      />
    </div>
    <div class="col-lg-6">
      <StatsChart
        :title="me ? 'Games started per month' : 'New games per month'"
        :loading="!daysLoaded || !gamesLoaded"
        :labels="monthLabels"
        :values="newGamesPerMonth"
        unit="games"
        color="rgba(13, 110, 253, 0.8)"
      />
    </div>
  </div>
</template>
