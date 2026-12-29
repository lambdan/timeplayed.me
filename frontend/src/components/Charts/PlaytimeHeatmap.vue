<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { formatDuration, iso8601Date } from "../../utils";
import {
  HEAT_COLORS,
  busiestDays,
  heatLevel,
  relativeHeatLevel,
} from "../../utils.heat";
import { toDays, type DaySeconds } from "../../utils.stats";
import type { Activity, Game, Platform, User } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import ActivityRow from "../ActivityRow.vue";
import { useAuthenticatedUser } from "../../composables/useAuthenticatedUser";

// playtime per day for the last 12 months, one column per week, like the recap calendar
const props = defineProps<{
  game?: Game;
  /** with game: also its child games */
  includeChildren?: boolean;
  user?: User;
  platform?: Platform;
  /** with platform: also its child platforms */
  includeChildPlatforms?: boolean;
}>();

// visitors can't see the activities of a day. pages wait for the logged in user
const { authenticatedUser } = useAuthenticatedUser();

const filter = computed(() => ({
  game: props.game?.id,
  include_children: props.includeChildren,
  user: props.user?.id,
  platform: props.platform?.id,
  include_child_platforms: props.includeChildPlatforms,
}));

const WEEKS = 53;
const DAY_MS = 86400000;

// the grid's dates are midnight UTC, only used as calendar days. the days
// themselves (from the by day chart) are in the viewer's time zone
function isoDay(d: Date): string {
  return d.toISOString().slice(0, 10);
}

/** local midnight of a "2026-12-17" day, and of the day after it */
function dayBounds(day: string): [number, number] {
  const start = new Date(`${day}T00:00`);
  const end = new Date(start);
  end.setDate(end.getDate() + 1);
  return [start.getTime(), end.getTime()];
}

const today = new Date(iso8601Date(new Date()));
// monday of the first week, so the last column is this week
const mondayOffset = (today.getUTCDay() + 6) % 7;
const start = new Date(
  today.getTime() - (mondayOffset + (WEEKS - 1) * 7) * DAY_MS,
);

/** every day in the grid, undefined for the days after today */
const cells = Array.from({ length: WEEKS * 7 }, (_, i) => {
  const d = new Date(start.getTime() + i * DAY_MS);
  return d > today ? undefined : isoDay(d);
});

const monthLabels = Array.from({ length: WEEKS }, (_, week) => {
  const monday = new Date(start.getTime() + week * 7 * DAY_MS);
  const prevMonday = new Date(monday.getTime() - 7 * DAY_MS);
  if (week > 0 && monday.getUTCMonth() === prevMonday.getUTCMonth()) return;
  return {
    week,
    name: monday.toLocaleDateString("en-US", {
      month: "short",
      timeZone: "UTC",
    }),
  };
}).filter((m) => m !== undefined);

const days = ref<DaySeconds[]>([]);
const loading = ref(true);

let latest = 0;
watch(
  filter,
  async () => {
    const request = ++latest;
    loading.value = true;
    // visitors can only get all of a user's days, not a range
    const allDays = props.user && !authenticatedUser.value;
    const byDay = await TimeplayedAPI.getChartsPlaytimeByDay({
      ...filter.value,
      // filters on when an activity ended, so start a day early
      after: allDays ? undefined : start.getTime() - DAY_MS,
    });
    if (request !== latest) return; // changed again meanwhile
    days.value = toDays(byDay);
    loading.value = false;
  },
  { immediate: true },
);

const seconds = computed(
  () => new Map(days.value.map((d) => [d.day, d.seconds])),
);

const top = computed(() => busiestDays(days.value.map((d) => d.seconds)));

// one user's hours mean something on their own, like on their recap. A game or platform
// adds up everyone's, so a popular one would be red every day
function color(day: string | undefined) {
  const s = day ? (seconds.value.get(day) ?? 0) : 0;
  if (props.user) return HEAT_COLORS[heatLevel(s)];
  return HEAT_COLORS[relativeHeatLevel(s, top.value)];
}

const total = computed(() =>
  cells.reduce(
    (sum, day) => sum + (day ? (seconds.value.get(day) ?? 0) : 0),
    0,
  ),
);
const daysPlayed = computed(
  () => cells.filter((day) => day && seconds.value.get(day)).length,
);

const hovered = ref<string>();
const selected = ref<string>();
const dayActivities = ref<Activity[]>();

function canSelect(day: string | undefined): day is string {
  return !!authenticatedUser.value && !!day && !!seconds.value.get(day);
}

/** the activities played on the day, with how much of each was on that day */
async function select(day: string) {
  if (selected.value === day) {
    selected.value = undefined;
    return;
  }
  selected.value = day;
  dayActivities.value = undefined;
  const [dayStart, dayEnd] = dayBounds(day);
  // after/before filter on when an activity ended, so also get the ones that ended the day after
  const activities = await TimeplayedAPI.getActivities({
    ...filter.value,
    after: dayStart,
    before: dayEnd + DAY_MS,
    order: "asc",
    limit: 500,
  });
  if (selected.value !== day) return; // clicked another day meanwhile
  dayActivities.value = activities.filter((a) => a.started < dayEnd);
}

function secondsOnDay(a: Activity, day: string): number {
  const [dayStart, dayEnd] = dayBounds(day);
  const start = Math.max(a.started, dayStart);
  const end = Math.min(a.ended, dayEnd);
  return Math.round((end - start) / 1000);
}

/** "19:18", or "Oct 22 19:18" if it's not on the selected day */
function time(ts: number): string {
  const d = new Date(ts);
  const t = d.toLocaleTimeString("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
  });
  if (iso8601Date(d) === selected.value) return t;
  return `${d.toLocaleDateString("en-US", { month: "short", day: "numeric" })} ${t}`;
}

// on small screens the grid scrolls, start at today
const scroller = ref<HTMLElement>();
watch(
  loading,
  async () => {
    await nextTick();
    if (scroller.value) scroller.value.scrollLeft = scroller.value.scrollWidth;
  },
  { immediate: true },
);

function dateLabel(day: string, weekday: "short" | "long" = "short"): string {
  return new Date(day).toLocaleDateString("en-US", {
    weekday,
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}
</script>

<template>
  <div class="card">
    <div class="card-body">
      <div v-if="loading" class="text-center">
        <div class="spinner-border spinner-border-sm" role="status"></div>
      </div>
      <template v-else>
        <div ref="scroller" class="overflow-x-auto">
          <div class="calendar" :style="{ '--weeks': WEEKS }">
            <div class="calendar-grid small text-body-secondary mb-1">
              <span
                v-for="m in monthLabels"
                :key="m.week"
                class="text-nowrap"
                :style="{ gridColumn: m.week + 1, gridRow: 1 }"
                >{{ m.name }}</span
              >
            </div>
            <div
              class="calendar-grid calendar-days"
              @mouseleave="hovered = undefined"
            >
              <div
                v-for="(day, i) in cells"
                :key="i"
                class="calendar-cell rounded-1"
                :class="{
                  invisible: day === undefined,
                  'border border-2 border-light': day && hovered === day,
                  'border border-2 border-primary': day && selected === day,
                }"
                :style="{ background: color(day) }"
                :role="canSelect(day) ? 'button' : undefined"
                @mouseenter="hovered = day"
                @click="canSelect(day) && select(day)"
              ></div>
            </div>
          </div>
        </div>
        <div class="d-flex flex-wrap align-items-center gap-1 mt-2 small">
          <div class="me-auto text-body-secondary">
            <template v-if="hovered">
              {{ dateLabel(hovered) }}:
              <b class="text-body">{{
                formatDuration(seconds.get(hovered) ?? 0)
              }}</b>
            </template>
            <template v-else>
              <b class="text-body">{{ formatDuration(total) }}</b> on
              <b class="text-body">{{ daysPlayed }}</b> days in the last 12
              months
              <template v-if="authenticatedUser">
                · click a day to see its activities
              </template>
            </template>
          </div>
        </div>

        <div v-if="selected" class="mt-3">
          <div class="d-flex align-items-center mb-2">
            <h3 class="h6 fw-bold mb-0 me-auto">
              {{ dateLabel(selected, "long") }}
              <span class="fw-normal text-body-secondary">
                · {{ formatDuration(seconds.get(selected) ?? 0) }}
                <template v-if="dayActivities">
                  · {{ dayActivities.length }} activities
                </template>
              </span>
            </h3>
            <button
              type="button"
              class="btn-close"
              aria-label="Close"
              @click="selected = undefined"
            ></button>
          </div>
          <div v-if="!dayActivities" class="text-center">
            <div class="spinner-border spinner-border-sm" role="status"></div>
          </div>
          <div v-else class="table-responsive">
            <table class="table table-sm table-hover mb-0 align-middle">
              <tbody>
                <ActivityRow
                  v-for="a in dayActivities"
                  :key="a.id"
                  :activity="a"
                  :showUser="!filter.user"
                  :showGame="!filter.game"
                  :showPlatform="!filter.platform"
                  :seconds="secondsOnDay(a, selected)"
                >
                  {{ time(a.started) }} – {{ time(a.ended) }}
                </ActivityRow>
              </tbody>
            </table>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
/* github style grid, one column per week, same as RecapCalendar */
.calendar {
  min-width: 640px;
}
.calendar-grid {
  display: grid;
  grid-template-columns: repeat(var(--weeks), 1fr);
  gap: 3px;
}
.calendar-days {
  grid-template-rows: repeat(7, auto);
  grid-auto-flow: column;
}
.calendar-cell {
  aspect-ratio: 1;
}
</style>
