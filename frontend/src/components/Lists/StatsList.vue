<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import type {
  GameWithStats,
  PlatformWithStats,
  User,
  UserWithStats,
} from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { formatDuration, iso8601Date } from "../../utils";
import DateRangerPicker from "../Misc/DateRangerPicker.vue";
import CroppedCover from "../Games/CroppedCover.vue";
import GameName from "../Games/GameName.vue";
import DiscordAvatar from "../DiscordAvatar.vue";
import PlatformBadge from "../Badges/PlatformBadge.vue";
import CalendarBasic from "../CalendarBasic.vue";
import { useAuthenticatedUser } from "../../composables/useAuthenticatedUser";

// every game, user or platform with its stats. sort, range and search are in the url
const props = defineProps<{
  kind: "games" | "users" | "platforms";
  /** only the games or platforms of this user, with their stats */
  user?: User;
}>();

const PAGE_SIZE = 50;

interface Row {
  id: number;
  seconds: number;
  activities: number;
  first?: number | null;
  last?: number | null;
  /** the values of the kind's count columns, by their sort */
  counts: Record<string, number>;
  game?: GameWithStats;
  user?: UserWithStats;
  platform?: PlatformWithStats;
}

interface Column {
  /** the api's sort */
  sort: string;
  label: string;
  /** bootstrap classes that hide it on small screens */
  hide?: string;
}

const COUNT_COLUMNS: Record<typeof props.kind, Column[]> = {
  games: [
    { sort: "user_count", label: "Users" },
    {
      sort: "platform_count",
      label: "Platforms",
      hide: "d-none d-md-table-cell",
    },
  ],
  users: [
    { sort: "game_count", label: "Games" },
    {
      sort: "platform_count",
      label: "Platforms",
      hide: "d-none d-md-table-cell",
    },
  ],
  platforms: [
    { sort: "user_count", label: "Users" },
    { sort: "game_count", label: "Games", hide: "d-none d-md-table-cell" },
  ],
};

const LAST_PLAYED: Column = {
  sort: "last_activity",
  label: "Last played",
  hide: "d-none d-md-table-cell",
};

const TITLES = { games: "Games", users: "Users", platforms: "Platforms" };
const CHILDREN_LABEL: Record<typeof props.kind, string> = {
  games: "Count child games in their parent",
  users: "",
  platforms: "Count child platforms in their parent",
};

const { authenticatedUser, loadingAuthenticatedUser } = useAuthenticatedUser();
// visitors don't see when users played, so only all time and no last played
const hideWhen = computed(
  () => props.kind === "users" && !authenticatedUser.value,
);
// for one user, Users is always 1
const countColumns = computed(() =>
  COUNT_COLUMNS[props.kind].filter(
    (c) => !(props.user && c.sort === "user_count"),
  ),
);

const columns = computed<Column[]>(() => [
  { sort: "playtime", label: "Playtime" },
  {
    sort: "activity_count",
    label: "Activities",
    hide: "d-none d-sm-table-cell",
  },
  ...countColumns.value,
  {
    sort: "first_activity",
    label: "First played",
    hide: "d-none d-lg-table-cell",
  },
  ...(hideWhen.value ? [] : [LAST_PLAYED]),
]);

// --- state, kept in the url ---

const route = useRoute();
const router = useRouter();

const sort = ref((route.query.sort as string) || "playtime");
const order = ref<"asc" | "desc">(route.query.order === "asc" ? "asc" : "desc");
const searchInput = ref((route.query.q as string) || "");
const search = ref(searchInput.value.trim());
const children = ref(route.query.children === "1");

// the range is a preset (range=-1 is all time), or from/to dates
const urlPreset = route.query.range ? Number(route.query.range) : -1;
const urlFrom = route.query.from
  ? new Date(`${route.query.from}T00:00`)
  : undefined;
const urlTo = route.query.to
  ? new Date(`${route.query.to}T23:59:59.999`)
  : undefined;
const after = ref<Date>();
const before = ref<Date>();
const range = ref<Record<string, string>>({});
const rangeReady = ref(false);

function onRange(data: {
  before: Date | undefined;
  after: Date | undefined;
  preset?: number;
}) {
  before.value = data.before;
  after.value = data.after;
  if (data.preset !== undefined) {
    range.value = data.preset === -1 ? {} : { range: String(data.preset) };
  } else if (data.after && data.before) {
    range.value = {
      from: iso8601Date(data.after),
      to: iso8601Date(data.before),
    };
  }
  rangeReady.value = true;
}

watch([sort, order, search, children, range], () => {
  router.replace({
    query: {
      ...(sort.value !== "playtime" ? { sort: sort.value } : {}),
      ...(order.value !== "desc" ? { order: order.value } : {}),
      ...(search.value ? { q: search.value } : {}),
      ...(children.value ? { children: "1" } : {}),
      ...range.value,
    },
  });
});

let searchTimeout: ReturnType<typeof setTimeout>;
function onSearchInput() {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => {
    search.value = searchInput.value.trim();
  }, 300);
}

function setSort(key: string) {
  if (sort.value === key) {
    order.value = order.value === "asc" ? "desc" : "asc";
    return;
  }
  sort.value = key;
  // a-z first for names, the most first for numbers
  order.value = key === "name" ? "asc" : "desc";
}

function sortIcon(key: string): string {
  if (sort.value !== key) return "";
  return order.value === "asc" ? "bi-caret-up-fill" : "bi-caret-down-fill";
}

// --- loading ---

const rows = ref<Row[]>([]);
const loading = ref(true);
const hasMore = ref(false);

async function fetchPage(offset: number): Promise<Row[]> {
  const query = {
    limit: PAGE_SIZE,
    offset,
    sort: sort.value as never,
    order: order.value,
    search: search.value || undefined,
    after: after.value?.getTime(),
    before: before.value?.getTime(),
  };
  if (props.kind === "games") {
    const games = await TimeplayedAPI.getGamesStats({
      ...query,
      user: props.user?.id,
      include_children: children.value,
    });
    return games.map((g) => ({
      id: g.id,
      seconds: g.stats.seconds,
      activities: g.stats.activity_count,
      first: g.stats.first_activity,
      last: g.stats.last_activity,
      counts: {
        user_count: g.stats.user_count,
        platform_count: g.stats.platform_count,
      },
      game: g,
    }));
  }
  if (props.kind === "users") {
    const users = await TimeplayedAPI.getUsersStats(query);
    return users.map((u) => ({
      id: u.id,
      seconds: u.stats.seconds,
      activities: u.stats.activity_count,
      first: u.stats.first_activity,
      last: u.stats.last_activity,
      counts: {
        game_count: u.stats.game_count,
        platform_count: u.stats.platform_count,
      },
      user: u,
    }));
  }
  const platforms = await TimeplayedAPI.getPlatformsStats({
    ...query,
    user: props.user?.id,
    include_child_platforms: children.value,
  });
  return platforms.map((p) => ({
    id: p.id,
    seconds: p.stats.seconds,
    activities: p.stats.activity_count,
    first: p.stats.first_activity,
    last: p.stats.last_activity,
    counts: {
      user_count: p.stats.user_count,
      game_count: p.stats.game_count,
    },
    platform: p,
  }));
}

let latest = 0;
async function load(more = false) {
  const request = ++latest;
  loading.value = true;
  if (!more) rows.value = [];
  const page = await fetchPage(rows.value.length);
  if (request !== latest) return; // something changed meanwhile
  rows.value.push(...page);
  hasMore.value = page.length === PAGE_SIZE;
  loading.value = false;
}

// waits for the pickers first range, and the logged in user (hideWhen)
watch(
  [
    sort,
    order,
    search,
    children,
    after,
    before,
    rangeReady,
    loadingAuthenticatedUser,
  ],
  () => {
    if (rangeReady.value && !loadingAuthenticatedUser.value) load();
  },
);
// visitors have no picker, and their url can be from someone logged in
watch(
  [loadingAuthenticatedUser, hideWhen],
  () => {
    if (loadingAuthenticatedUser.value || !hideWhen.value) return;
    if (sort.value === LAST_PLAYED.sort) sort.value = "playtime";
    after.value = undefined;
    before.value = undefined;
    range.value = {};
    rangeReady.value = true;
  },
  { immediate: true },
);
</script>

<template>
  <div class="card">
    <!-- a user's page has their name as its title -->
    <component :is="user ? 'h2' : 'h1'" class="card-header">{{
      TITLES[kind]
    }}</component>
    <div class="card-body">
      <div class="row g-2 mb-3">
        <div v-if="!loadingAuthenticatedUser && !hideWhen" class="col-md">
          <DateRangerPicker
            class="mb-n2"
            :toggleable="true"
            :preset="urlFrom && urlTo ? undefined : urlPreset"
            :after="urlFrom"
            :before="urlTo"
            @updated:both="onRange"
          />
        </div>
        <div class="col-md">
          <input
            v-model="searchInput"
            @input="onSearchInput"
            type="search"
            class="form-control"
            :placeholder="`Search ${kind}`"
          />
        </div>
        <div v-if="kind !== 'users'" class="col-12">
          <div class="form-check form-switch">
            <input
              :id="`children-${kind}`"
              v-model="children"
              class="form-check-input"
              type="checkbox"
              role="switch"
            />
            <label class="form-check-label" :for="`children-${kind}`">
              {{ CHILDREN_LABEL[kind] }}
            </label>
          </div>
        </div>
      </div>

      <div class="table-responsive">
        <table class="table table-hover align-middle mb-0">
          <thead>
            <tr class="text-nowrap">
              <th class="text-body-secondary">#</th>
              <th>
                <button
                  type="button"
                  class="btn btn-link p-0 fw-bold text-reset text-decoration-none"
                  @click="setSort('name')"
                >
                  Name <i class="bi" :class="sortIcon('name')"></i>
                </button>
              </th>
              <th
                v-for="c in columns"
                :key="c.sort"
                class="text-end"
                :class="c.hide"
              >
                <button
                  type="button"
                  class="btn btn-link p-0 fw-bold text-reset text-decoration-none text-nowrap"
                  @click="setSort(c.sort)"
                >
                  <i class="bi" :class="sortIcon(c.sort)"></i> {{ c.label }}
                </button>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, i) in rows" :key="row.id">
              <td class="text-body-secondary">{{ i + 1 }}</td>
              <td class="text-break">
                <a
                  v-if="row.game"
                  :href="`/game/${row.id}`"
                  class="d-flex align-items-center gap-2 link-underline link-underline-opacity-0"
                >
                  <CroppedCover
                    class="d-none d-sm-block flex-shrink-0"
                    :gameId="row.id"
                    thumbnail
                    style="width: 32px"
                  />
                  <GameName :game="row.game" />
                </a>
                <a
                  v-else-if="row.user"
                  :href="`/user/${row.id}`"
                  class="d-flex align-items-center gap-2 link-underline link-underline-opacity-0"
                >
                  <DiscordAvatar
                    class="flex-shrink-0"
                    :user="row.user"
                    :maxWidth="32"
                  />
                  {{ row.user.display_name }}
                </a>
                <a
                  v-else-if="row.platform"
                  :href="`/platform/${row.id}`"
                  class="d-flex align-items-center gap-2 link-underline link-underline-opacity-0"
                >
                  <PlatformBadge
                    class="flex-shrink-0"
                    :platform="row.platform"
                    :showName="false"
                  />
                  {{ row.platform.display_name }}
                </a>
              </td>
              <td class="text-end text-nowrap">
                {{ formatDuration(row.seconds) }}
              </td>
              <td class="text-end d-none d-sm-table-cell">
                {{ row.activities }}
              </td>
              <td
                v-for="c in countColumns"
                :key="c.sort"
                class="text-end"
                :class="c.hide"
              >
                {{ row.counts[c.sort] }}
              </td>
              <td class="text-end text-nowrap d-none d-lg-table-cell">
                <CalendarBasic v-if="row.first" :date="row.first" />
              </td>
              <td
                v-if="!hideWhen"
                class="text-end text-nowrap d-none d-md-table-cell"
              >
                <CalendarBasic v-if="row.last" :date="row.last" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <p
        v-if="!loading && rows.length === 0"
        class="text-center text-body-secondary my-3"
      >
        Nothing found
      </p>
      <div v-if="loading" class="text-center my-3">
        <div class="spinner-border spinner-border-sm" role="status"></div>
      </div>
      <div v-else-if="hasMore" class="text-center mt-3">
        <button type="button" class="btn btn-primary" @click="load(true)">
          Show more
        </button>
      </div>
    </div>
  </div>
</template>
