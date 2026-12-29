<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import type { Activity, Platform, User } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { formatDate, timeAgo } from "../../utils";
import { useLookups } from "../../composables/useLookups";
import CroppedCover from "../Games/CroppedCover.vue";
import GameName from "../Games/GameName.vue";
import GamePicker from "../Games/GamePicker.vue";
import DurationBadge from "../Badges/DurationBadge.vue";
import PlatformBadge from "../Badges/PlatformBadge.vue";

// all of a user's activities, to sort and filter. both are only kept in the url, so other
// pages can link to it filtered
const props = defineProps<{ user: User }>();

const PAGE_SIZE = 100;
const DEFAULT_SORT = "timestamp";

/** sort is the api's, hide are bootstrap classes that hide it on small screens */
const COLUMNS = [
  { sort: "id", label: "ID", hide: "d-none d-lg-table-cell" },
  { sort: "game", label: "Game" },
  { sort: "platform", label: "Platform", hide: "d-none d-md-table-cell" },
  { sort: "started", label: "Started", hide: "d-none d-lg-table-cell" },
  { sort: DEFAULT_SORT, label: "Ended" },
  { sort: "seconds", label: "Duration" },
];

const lookups = useLookups();

// --- sort and filters, in the url ---

const FILTERS = ["game", "platform", "from", "to", "min", "max"];

const route = useRoute();
const router = useRouter();

/** undefined removes it */
function setQuery(changes: Record<string, string | number | undefined>) {
  router.replace({ query: { ...route.query, ...changes } });
}

function queryNumber(key: string): number | undefined {
  const value = Number(route.query[key] || undefined);
  return Number.isNaN(value) ? undefined : value;
}

/** a day from the url and a local time, in milliseconds */
function queryTime(key: string, time: string): number | undefined {
  const value = new Date(`${route.query[key]}T${time}`).getTime();
  return Number.isNaN(value) ? undefined : value;
}

/** minutes from the url, in seconds */
function querySeconds(key: string): number | undefined {
  const minutes = queryNumber(key);
  return minutes === undefined ? undefined : Math.round(minutes * 60);
}

/** when a date or minutes field changed. half typed dates aren't valid yet */
function onField(key: string, event: Event) {
  const input = event.target as HTMLInputElement;
  if (input.validity.valid) setQuery({ [key]: input.value || undefined });
}

const gameId = computed({
  get: () => queryNumber("game") ?? null,
  set: (id) => setQuery({ game: id ?? undefined }),
});
const platformId = computed({
  get: () => queryNumber("platform"),
  set: (id) => setQuery({ platform: id }),
});
const filtered = computed(() => FILTERS.some((key) => route.query[key]));
const sort = computed(() => {
  const known = COLUMNS.some((c) => c.sort === route.query.sort);
  return known ? (route.query.sort as string) : DEFAULT_SORT;
});
const order = computed(() => (route.query.order === "asc" ? "asc" : "desc"));

function clearFilters() {
  setQuery(Object.fromEntries(FILTERS.map((key) => [key, undefined])));
}

function setSort(key: string) {
  // a-z first for names, newest and longest first for the rest
  let newOrder = key === "game" || key === "platform" ? "asc" : "desc";
  if (sort.value === key) newOrder = order.value === "asc" ? "desc" : "asc";
  setQuery({ sort: key, order: newOrder });
}

function sortIcon(key: string): string {
  if (sort.value !== key) return "";
  return order.value === "asc" ? "bi-caret-up-fill" : "bi-caret-down-fill";
}

// the platforms they've played on. parents too, those also find their children
const platforms = ref<Platform[]>([]);
onMounted(async () => {
  const query = { user: props.user.id, limit: 100 };
  const lists = await Promise.all([
    TimeplayedAPI.getPlatformsStats(query),
    TimeplayedAPI.getPlatformsStats({
      ...query,
      include_child_platforms: true,
    }),
  ]);
  const byId = new Map(lists.flat().map((p) => [p.id, p]));
  platforms.value = [...byId.values()].sort((a, b) =>
    a.display_name.localeCompare(b.display_name),
  );
});

// --- loading ---

const activities = ref<Activity[]>([]);
const loading = ref(true);
const failed = ref(false);
const hasMore = ref(false);
// to ignore answers from before the sort or filters changed
let latest = 0;

async function load(more = false) {
  const request = ++latest;
  loading.value = true;
  failed.value = false;
  if (!more) activities.value = [];
  try {
    const page = await TimeplayedAPI.getActivities({
      user: props.user.id,
      // only works on their own list
      include_hidden: true,
      game: queryNumber("game"),
      include_children: true,
      platform: queryNumber("platform"),
      include_child_platforms: true,
      after: queryTime("from", "00:00"),
      before: queryTime("to", "23:59:59.999"),
      min_seconds: querySeconds("min"),
      max_seconds: querySeconds("max"),
      sort: sort.value as never,
      order: order.value,
      offset: activities.value.length,
      limit: PAGE_SIZE,
    });
    if (request !== latest) return;
    activities.value.push(...page);
    hasMore.value = page.length === PAGE_SIZE;
  } catch {
    if (request !== latest) return;
    failed.value = true;
    hasMore.value = false;
  }
  loading.value = false;
}

watch(
  () => route.query,
  () => load(),
  { immediate: true },
);
</script>

<template>
  <div class="card">
    <h2 class="card-header">Activities</h2>
    <div class="card-body">
      <div class="row g-2 mb-3">
        <div class="col-12 col-md-6 col-lg-4">
          <label for="filter-game" class="form-label small mb-0">Game</label>
          <GamePicker id="filter-game" v-model="gameId" :userId="user.id" />
        </div>
        <div class="col-12 col-md-6 col-lg-2">
          <label for="filter-platform" class="form-label small mb-0"
            >Platform</label
          >
          <select id="filter-platform" v-model="platformId" class="form-select">
            <option :value="undefined">All</option>
            <option v-for="p in platforms" :key="p.id" :value="p.id">
              {{ p.display_name }}
            </option>
          </select>
        </div>
        <div class="col-6 col-md-3 col-lg-2">
          <label for="filter-from" class="form-label small mb-0">From</label>
          <input
            id="filter-from"
            type="date"
            min="2000-01-01"
            class="form-control"
            :value="route.query.from"
            @change="onField('from', $event)"
          />
        </div>
        <div class="col-6 col-md-3 col-lg-2">
          <label for="filter-to" class="form-label small mb-0">To</label>
          <input
            id="filter-to"
            type="date"
            min="2000-01-01"
            class="form-control"
            :value="route.query.to"
            @change="onField('to', $event)"
          />
        </div>
        <div class="col-12 col-md-6 col-lg-2">
          <label for="filter-min" class="form-label small mb-0">Minutes</label>
          <div class="input-group">
            <input
              id="filter-min"
              type="number"
              min="0"
              step="any"
              class="form-control"
              placeholder="Min"
              aria-label="Minimum minutes"
              :value="route.query.min"
              @change="onField('min', $event)"
            />
            <input
              type="number"
              min="0"
              step="any"
              class="form-control"
              placeholder="Max"
              aria-label="Maximum minutes"
              :value="route.query.max"
              @change="onField('max', $event)"
            />
          </div>
        </div>
        <div v-if="filtered" class="col-12">
          <button
            type="button"
            class="btn btn-sm btn-outline-secondary"
            @click="clearFilters"
          >
            Clear filters
          </button>
        </div>
      </div>

      <div class="table-responsive">
        <table class="table table-sm table-hover align-middle mb-0">
          <thead>
            <tr>
              <th v-for="c in COLUMNS" :key="c.sort" :class="c.hide">
                <button
                  type="button"
                  class="btn btn-link p-0 fw-bold text-reset text-decoration-none text-nowrap"
                  @click="setSort(c.sort)"
                >
                  {{ c.label }} <i class="bi" :class="sortIcon(c.sort)"></i>
                </button>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in activities" :key="a.id">
              <td class="d-none d-lg-table-cell">
                <a
                  :href="`/activity/${a.id}`"
                  class="link-underline link-underline-opacity-0"
                  >{{ a.id }}</a
                >
              </td>
              <td class="text-break">
                <div class="d-flex align-items-center gap-2">
                  <CroppedCover
                    class="d-none d-md-block flex-shrink-0"
                    :gameId="a.game_id"
                    thumbnail
                    style="width: 28px"
                  />
                  <template v-if="lookups.game(a.game_id)">
                    <!-- a hidden game has no page -->
                    <span v-if="a.hidden" class="text-body-secondary"
                      ><GameName :game="lookups.game(a.game_id)!"
                    /></span>
                    <a
                      v-else
                      :href="`/game/${a.game_id}`"
                      class="link-underline link-underline-opacity-0"
                      ><GameName :game="lookups.game(a.game_id)!"
                    /></a>
                  </template>
                </div>
              </td>
              <td class="d-none d-md-table-cell">
                <PlatformBadge
                  v-if="lookups.platform(a.platform_id)"
                  :platform="lookups.platform(a.platform_id)!"
                />
              </td>
              <td
                class="text-nowrap d-none d-lg-table-cell"
                :title="timeAgo(a.started)"
              >
                {{ formatDate(a.started) }}
              </td>
              <td class="text-nowrap" :title="timeAgo(a.ended)">
                {{ formatDate(a.ended) }}
              </td>
              <td class="text-nowrap">
                <DurationBadge
                  :seconds="a.seconds"
                  :href="`/activity/${a.id}`"
                  :title="`${a.seconds} seconds`"
                />
                <!-- only its user sees it -->
                <i
                  v-if="a.hidden"
                  class="bi bi-eye-slash text-warning ms-1"
                  title="This activity is hidden and not included in stats"
                ></i>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="loading" class="text-center my-3">
        <div class="spinner-border spinner-border-sm" role="status"></div>
      </div>
      <p v-else-if="failed" class="text-center text-body-secondary my-3">
        Loading failed
      </p>
      <p
        v-else-if="activities.length === 0"
        class="text-center text-body-secondary my-3"
      >
        Nothing found
      </p>
      <div v-if="!loading && hasMore" class="text-center mt-3">
        <button type="button" class="btn btn-primary" @click="load(true)">
          Show more
        </button>
      </div>
    </div>
  </div>
</template>
