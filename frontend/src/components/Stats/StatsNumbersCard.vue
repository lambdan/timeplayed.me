<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { Totals, User } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { formatDuration, iso8601Date } from "../../utils";
import {
  busiest,
  daysSince,
  monthLabel,
  secondsPerMonth,
  type DaySeconds,
} from "../../utils.stats";

/** label and value, undefined while loading */
type Figure = [string, string | undefined];

// the latest and all time numbers, for everyone or one user
const props = withDefaults(
  defineProps<{
    title: string;
    heading?: "h1" | "h2";
    user?: User;
    /** playtime per day, from the page since it can need it for charts too. undefined while loading */
    days?: DaySeconds[];
  }>(),
  { heading: "h2", user: undefined, days: undefined },
);

const totals = ref<Totals>();
const week = ref<Totals>();
const playingCount = ref<number>();

const HOUR = 3600;
const WEEK_MS = 7 * 24 * 60 * 60 * 1000;
const NOTHING = "-";
// only make sense for several players, left out for one user
const EVERYONE_ONLY = [
  "Playing now",
  "Players last 7 days",
  "Players",
  "Average per player",
];

// to ignore answers from before the user changed
let latest = 0;

// each number shows up as soon as its data is in
function load() {
  const request = ++latest;
  const users = props.user ? String(props.user.id) : undefined;
  totals.value = undefined;
  week.value = undefined;
  playingCount.value = undefined;

  TimeplayedAPI.getTotals({ users }).then((t) => {
    if (request === latest) totals.value = t;
  });
  TimeplayedAPI.getTotals({ users, after: Date.now() - WEEK_MS }).then((t) => {
    if (request === latest) week.value = t;
  });
  if (!users) {
    TimeplayedAPI.getPlaying().then((playing) => {
      if (request !== latest) return;
      playingCount.value = new Set(playing.map((p) => p.user_id)).size;
    });
  }
}

watch(() => props.user?.id, load, { immediate: true });

function average(seconds: number, count: number): string {
  return count ? formatDuration(seconds / count) : NOTHING;
}

const latestFigures = computed((): Figure[] => [
  ["Playing now", playingCount.value?.toLocaleString("en")],
  ["Time played last 7 days", week.value && formatDuration(week.value.seconds)],
  ["Players last 7 days", week.value?.user_count.toLocaleString("en")],
  ["Games last 7 days", week.value?.game_count.toLocaleString("en")],
]);

const totalFigures = computed((): Figure[] => {
  const t = totals.value;
  return [
    [
      "Time played",
      t && `${Math.round(t.seconds / HOUR).toLocaleString("en")} hours`,
    ],
    ["Activities", t?.activity_count.toLocaleString("en")],
    ["Players", t?.user_count.toLocaleString("en")],
    ["Games", t?.game_count.toLocaleString("en")],
    ["Platforms", t?.platform_count.toLocaleString("en")],
    ["Average session", t && average(t.seconds, t.activity_count)],
    ["Average per player", t && average(t.seconds, t.user_count)],
    [
      "Tracking since",
      t && (t.first_activity ? iso8601Date(t.first_activity) : NOTHING),
    ],
  ];
});

const dayFigures = computed((): Figure[] => {
  const days = props.days;
  if (!days) {
    return [
      ["Average per day", undefined],
      ["Days with activity", undefined],
      ["Busiest day", undefined],
      ["Busiest month", undefined],
    ];
  }
  const tracked = days.length ? daysSince(days[0].day) : 0;
  const played = days.filter((d) => d.seconds > 0).length;
  const day = busiest(days);
  const month = busiest(
    [...secondsPerMonth(days)].map(([month, seconds]) => ({ month, seconds })),
  );
  return [
    ["Average per day", totals.value && average(totals.value.seconds, tracked)],
    [
      "Days with activity",
      `${played.toLocaleString("en")} of ${tracked.toLocaleString("en")}`,
    ],
    [
      "Busiest day",
      day ? `${day.day} (${formatDuration(day.seconds)})` : NOTHING,
    ],
    [
      "Busiest month",
      month
        ? `${monthLabel(month.month)} (${formatDuration(month.seconds)})`
        : NOTHING,
    ],
  ];
});

const figures = computed(() =>
  [...latestFigures.value, ...totalFigures.value, ...dayFigures.value].filter(
    ([label]) => !props.user || !EVERYONE_ONLY.includes(label),
  ),
);
</script>

<template>
  <div class="card">
    <component :is="heading" class="card-header">{{ title }}</component>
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
</template>
