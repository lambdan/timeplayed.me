<script setup lang="ts">
import { onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  AdminAPI,
  type AdminActivity,
  type AdminActivitySort,
} from "../../admin.client";
import { useLookups } from "../../composables/useLookups";
import { formatDate, formatDuration } from "../../utils";
import AdminActivityEditor from "./AdminActivityEditor.vue";

const PAGE_SIZE = 100;

const route = useRoute();
const router = useRouter();
const lookups = useLookups();

// the public api leaves out hidden games, so game names come from the admin api
const gameNames = reactive(new Map<number, string>());
const requestedGames = new Set<number>(); // only fetch each once
function gameName(id: number): string | undefined {
  if (!requestedGames.has(id)) {
    requestedGames.add(id);
    AdminAPI.getGame(id).then((g) => gameNames.set(id, g.name));
  }
  return gameNames.get(id);
}

const activities = ref<AdminActivity[]>([]);
const hasMore = ref(false);
const error = ref("");

// filters, strings because they're bound to inputs
const filters = ref({ user: "", game: "", platform: "" });
// newest or longest first
const sort = ref<AdminActivitySort>("timestamp");
const includeHidden = ref(false);
const openId = ref("");
const selectedId = ref<number>();

function asNumber(s: string) {
  return parseInt(s) || undefined;
}

function filterQuery() {
  return {
    user: asNumber(filters.value.user),
    game: asNumber(filters.value.game),
    platform: asNumber(filters.value.platform),
    sort: sort.value === "timestamp" ? undefined : sort.value,
  };
}

async function fetchActivities(append = false) {
  try {
    error.value = "";
    // ones hidden since they were loaded no longer count towards the offset
    const loaded = activities.value.filter(
      (a) => includeHidden.value || !a.hidden,
    );
    const offset = append ? loaded.length : 0;
    const page = await AdminAPI.getActivities({
      ...filterQuery(),
      include_hidden: includeHidden.value,
      offset,
      limit: PAGE_SIZE,
    });
    activities.value = append ? [...activities.value, ...page] : page;
    hasMore.value = page.length === PAGE_SIZE;
  } catch (e: any) {
    error.value = e.message;
  }
}

async function toggleHidden(a: AdminActivity) {
  try {
    error.value = "";
    const hidden = !a.hidden;
    a.hidden = (await AdminAPI.patchActivity(a.id, { hidden })).hidden;
  } catch (e: any) {
    error.value = e.message;
  }
}

function updateQuery(id?: number) {
  const include_hidden = includeHidden.value ? "true" : undefined;
  return router.replace({
    query: { tab: "activities", ...filterQuery(), include_hidden, id },
  });
}

async function select(id?: number) {
  // cancelled if there are unsaved changes the user wants to keep
  const failure = await updateQuery(id);
  // the editor is above the list
  if (!failure && id) window.scrollTo({ top: 0, behavior: "smooth" });
}

function applyFilters() {
  updateQuery(selectedId.value);
  fetchActivities();
}

function setSort(key: AdminActivitySort) {
  sort.value = key;
  applyFilters();
}

function openActivity() {
  const id = asNumber(openId.value);
  if (id) select(id);
}

watch(
  () => route.query.id,
  () => {
    selectedId.value = asNumber(route.query.id as string);
  },
  { immediate: true },
);

onMounted(() => {
  for (const key of ["user", "game", "platform"] as const) {
    filters.value[key] = (route.query[key] as string) ?? "";
  }
  if (route.query.sort === "seconds") sort.value = "seconds";
  includeHidden.value = route.query.include_hidden === "true";
  fetchActivities();
});
</script>

<template>
  <div>
    <div v-if="error" class="alert alert-danger">{{ error }}</div>

    <AdminActivityEditor
      v-if="selectedId"
      :key="selectedId"
      :activity-id="selectedId"
      class="mb-3"
      @close="select(undefined)"
      @changed="fetchActivities()"
      @deleted="
        select(undefined);
        fetchActivities();
      "
    />

    <div class="row g-2 mb-2">
      <div class="col-6 col-md-2">
        <input
          v-model="filters.user"
          class="form-control"
          type="number"
          placeholder="User ID"
          @keydown.enter="applyFilters"
        />
      </div>
      <div class="col-6 col-md-2">
        <input
          v-model="filters.game"
          class="form-control"
          type="number"
          placeholder="Game ID"
          @keydown.enter="applyFilters"
        />
      </div>
      <div class="col-6 col-md-2">
        <input
          v-model="filters.platform"
          class="form-control"
          type="number"
          placeholder="Platform ID"
          @keydown.enter="applyFilters"
        />
      </div>
      <div class="col-6 col-md-2">
        <button class="btn btn-outline-primary w-100" @click="applyFilters">
          Filter
        </button>
      </div>
      <div class="col-12 col-md-4">
        <div class="input-group">
          <input
            v-model="openId"
            class="form-control"
            type="number"
            placeholder="Activity ID"
            @keydown.enter="openActivity"
          />
          <button class="btn btn-outline-secondary" @click="openActivity">
            Open
          </button>
        </div>
      </div>
    </div>

    <div class="form-check mb-2">
      <input
        id="activities-include-hidden"
        v-model="includeHidden"
        class="form-check-input"
        type="checkbox"
        @change="applyFilters"
      />
      <label class="form-check-label" for="activities-include-hidden">
        Include hidden
      </label>
    </div>

    <div class="table-responsive">
      <table class="table table-hover table-sm align-middle">
        <thead>
          <tr>
            <th>ID</th>
            <th class="text-nowrap">
              <button
                type="button"
                class="btn btn-link p-0 fw-bold text-reset text-decoration-none"
                @click="setSort('timestamp')"
              >
                Ended
                <i
                  v-if="sort === 'timestamp'"
                  class="bi bi-caret-down-fill"
                ></i>
              </button>
            </th>
            <th class="text-nowrap">
              <button
                type="button"
                class="btn btn-link p-0 fw-bold text-reset text-decoration-none"
                @click="setSort('seconds')"
              >
                Duration
                <i v-if="sort === 'seconds'" class="bi bi-caret-down-fill"></i>
              </button>
            </th>
            <th></th>
            <th>Game</th>
            <th class="d-none d-md-table-cell">User</th>
            <th class="d-none d-md-table-cell">Platform</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="a in activities"
            :key="a.id"
            role="button"
            :class="{ 'table-active': selectedId === a.id }"
            @click="select(a.id)"
          >
            <td>{{ a.id }}</td>
            <td class="text-nowrap">{{ formatDate(a.ended) }}</td>
            <td class="text-nowrap">{{ formatDuration(a.seconds, true) }}</td>
            <td>
              <!-- the open editor would keep showing the old value -->
              <button
                type="button"
                class="btn btn-sm"
                :class="a.hidden ? 'btn-warning' : 'btn-outline-secondary'"
                :title="a.hidden ? 'Hidden, click to show' : 'Hide'"
                :aria-label="a.hidden ? 'Show' : 'Hide'"
                :disabled="selectedId === a.id"
                @click.stop="toggleHidden(a)"
              >
                <i :class="a.hidden ? 'bi bi-eye-slash' : 'bi bi-eye'"></i>
              </button>
            </td>
            <td>
              {{ gameName(a.game_id) ?? `#${a.game_id}` }}
            </td>
            <td class="d-none d-md-table-cell">
              {{ lookups.user(a.user_id)?.display_name ?? `#${a.user_id}` }}
            </td>
            <td class="d-none d-md-table-cell">
              {{
                lookups.platform(a.platform_id)?.display_name ??
                `#${a.platform_id}`
              }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="activities.length === 0" class="text-body-secondary">
      No activities found
    </div>
    <button
      v-if="hasMore"
      class="btn btn-outline-secondary btn-sm"
      @click="fetchActivities(true)"
    >
      Load more
    </button>
  </div>
</template>
