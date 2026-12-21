<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { GameWithStats, Totals, UserWithStats } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import { formatDuration, iso8601Date } from "../utils";
import {
  busiest,
  daysSince,
  countPerMonth,
  monthLabel,
  monthsSince,
  totalOverTime,
  secondsPerMonth,
  hoursPerMonth,
  hoursPerWeekday,
  toDays,
  WEEKDAYS,
  type DaySeconds,
} from "../utils.stats";
import StatsChart from "../components/Charts/StatsChart.vue";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import { useOnlyMe } from "../composables/useOnlyMe";

const HOUR = 3600;

const { loadingAuthenticatedUser } = useAuthenticatedUser();
// the navbar toggle: only the user's own playtime, without the per player numbers
const { me } = useOnlyMe();

const totals = ref<Totals>();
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
  totals.value = undefined;
  daysLoaded.value = false;
  usersLoaded.value = false;
  gamesLoaded.value = false;

  TimeplayedAPI.getTotals({ users: user ? String(user) : undefined }).then(
    (t) => {
      if (request !== latest) return;
      totals.value = t;
    },
  );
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

const busiestDay = computed(() => busiest(days.value));
const busiestMonth = computed(() =>
  busiest(
    [...secondsPerMonth(days.value)].map(([month, seconds]) => ({
      month,
      seconds,
    })),
  ),
);

const daysTracked = computed(() => {
  if (days.value.length === 0) return 0;
  return daysSince(days.value[0].day);
});
const daysPlayed = computed(
  () => days.value.filter((d) => d.seconds > 0).length,
);

const PER_PLAYER = ["Players", "Average per player"];

/** the numbers at the top, label and value (undefined while loading) */
const figures = computed(() => {
  const t = totals.value;
  const d = daysLoaded.value;
  const out: [string, string | undefined][] = [
    [
      "Time played",
      t && `${Math.round(t.seconds / HOUR).toLocaleString("en")} hours`,
    ],
    ["Activities", t?.activity_count.toLocaleString("en")],
    ["Players", t?.user_count.toLocaleString("en")],
    ["Games", t?.game_count.toLocaleString("en")],
    ["Platforms", t?.platform_count.toLocaleString("en")],
    ["Average session", t && formatDuration(t.seconds / t.activity_count)],
    ["Average per player", t && formatDuration(t.seconds / t.user_count)],
    [
      "Average per day",
      t && d ? formatDuration(t.seconds / daysTracked.value) : undefined,
    ],
    [
      "Days with activity",
      d
        ? `${daysPlayed.value.toLocaleString("en")} of ${daysTracked.value.toLocaleString("en")}`
        : undefined,
    ],
    [
      "Tracking since",
      t?.first_activity ? iso8601Date(t.first_activity) : undefined,
    ],
    [
      "Busiest day",
      busiestDay.value &&
        `${busiestDay.value.day} (${formatDuration(busiestDay.value.seconds)})`,
    ],
    [
      "Busiest month",
      busiestMonth.value &&
        `${monthLabel(busiestMonth.value.month)} (${formatDuration(busiestMonth.value.seconds)})`,
    ],
  ];
  // only one player with the toggle on Me
  if (me.value) {
    return out.filter(([label]) => !PER_PLAYER.includes(label));
  }
  return out;
});
</script>

<template>
  <div class="row g-4">
    <div class="col-12">
      <div class="card">
        <h1 class="card-header">Stats</h1>
        <div class="card-body">
          <div class="row g-3">
            <div
              v-for="[label, value] in figures"
              :key="label"
              class="col-6 col-md-4 col-lg-3"
            >
              <div class="text-body-secondary small">{{ label }}</div>
              <div v-if="value" class="fs-5 fw-semibold">{{ value }}</div>
              <div v-else class="fs-5 placeholder-glow">
                <span class="placeholder col-6"></span>
              </div>
            </div>
          </div>
        </div>
      </div>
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
