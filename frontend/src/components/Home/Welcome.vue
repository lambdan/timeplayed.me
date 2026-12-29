<script setup lang="ts">
import { computed, ref } from "vue";
import type { Totals, User } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { formatDuration, iso8601Date } from "../../utils";
import { heatBadgeStyle } from "../../utils.heat";
import { toDays } from "../../utils.stats";
import DiscordAvatar from "../DiscordAvatar.vue";

// welcomes the logged in user with their last 7 days: today and the 6 days before it
const props = defineProps<{ user: User }>();

const DAY_MS = 24 * 60 * 60 * 1000;
const WEEK_MS = 7 * DAY_MS;

const now = new Date();
const days = Array.from(
  { length: 7 },
  (_, i) => new Date(now.getFullYear(), now.getMonth(), now.getDate() - 6 + i),
);
const start = days[0].getTime();

const week = ref<Totals>();
const weekBefore = ref<Totals>();
const secondsPerDay = ref(new Map<string, number>());

async function loadTotals() {
  const users = String(props.user.id);
  [week.value, weekBefore.value] = await Promise.all([
    TimeplayedAPI.getTotals({ users, after: start }),
    // until the same time of day, since today isn't over
    TimeplayedAPI.getTotals({
      users,
      after: start - WEEK_MS,
      before: now.getTime() - WEEK_MS,
    }),
  ]);
}

async function loadDays() {
  const byDay = await TimeplayedAPI.getChartsPlaytimeByDay({
    user: props.user.id,
    // filters on when an activity ended, so start a day early
    after: start - DAY_MS,
  });
  secondsPerDay.value = new Map(toDays(byDay).map((d) => [d.day, d.seconds]));
}

loadTotals();
loadDays();

const comparison = computed(() => {
  if (!week.value || !weekBefore.value) return "";
  const difference = week.value.seconds - weekBefore.value.seconds;
  if (difference === 0) return "same as the week before";
  const direction = difference > 0 ? "more" : "less";
  return `${formatDuration(Math.abs(difference))} ${direction} than the week before`;
});

function secondsOn(day: Date): number {
  return secondsPerDay.value.get(iso8601Date(day)) ?? 0;
}

function weekday(day: Date): string {
  return day.toLocaleDateString("en-US", { weekday: "short" });
}

function hours(seconds: number): string {
  return seconds ? `${(seconds / 3600).toFixed(1)}h` : "0h";
}
</script>

<template>
  <div class="row align-items-center g-3">
    <div class="col-auto">
      <DiscordAvatar :user="user" :maxWidth="96" />
    </div>
    <div class="col">
      <h1 class="fw-bold text-break mb-1">Welcome back, {{ user.name }}</h1>
      <div v-if="week">
        <b class="fs-5">{{ formatDuration(week.seconds) }}</b>
        <span class="text-body-secondary">
          in the last 7 days, {{ comparison }}</span
        >
      </div>
      <div v-else class="placeholder-glow">
        <span class="placeholder col-6"></span>
      </div>
    </div>
    <div class="col-12 col-lg-auto d-flex gap-1">
      <div
        v-for="day in days"
        :key="day.getTime()"
        class="flex-fill rounded text-center small px-lg-2 py-2"
        :style="heatBadgeStyle(secondsOn(day))"
        :title="`${iso8601Date(day)}: ${formatDuration(secondsOn(day))}`"
      >
        <div>{{ weekday(day) }}</div>
        <b>{{ hours(secondsOn(day)) }}</b>
      </div>
    </div>
  </div>
</template>
