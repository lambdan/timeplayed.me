<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import {
  AdminAPI,
  type AdminGame,
  type AdminGamePatch,
  type IGDBSearchResult,
} from "../../admin.client";
import { TimeplayedAPI } from "../../api.client";
import type { PlatformWithStats, UserWithStats } from "../../api.models";
import { formatDuration, iso8601Date } from "../../utils";
import { clearCachedGame } from "../../utils.cache";
import PlatformBadge from "../Badges/PlatformBadge.vue";
import IGDBResults from "../Games/IGDBResults.vue";
import AdminCoverInput from "./AdminCoverInput.vue";
import GamePicker from "../Games/GamePicker.vue";

const PAGE_SIZE = 100;
const EMPTY_QUEUE = {
  review: "Nothing to review",
  not_on_igdb: "No games marked as not on IGDB",
};

// "review": pending games and games without cover art, "not_on_igdb": games marked as
// not on igdb (id 0) without a cover, to look for again later
const mode = ref<"review" | "not_on_igdb">("review");
const queue = ref<AdminGame[]>([]);
const hasMore = ref(false);
const index = ref(0);
const game = computed<AdminGame | undefined>(() => queue.value[index.value]);
const error = ref("");
const message = ref("");
const busy = ref(false);
// goes along with whichever decision is made
const nsfw = ref(false);

const players = ref<UserWithStats[]>([]);
const platforms = ref<PlatformWithStats[]>([]);

const igdbQuery = ref("");
const igdbResults = ref<IGDBSearchResult[]>();
const searching = ref(false);

// games are often a dlc or edition of another game, "Name: Subtitle" -> "Name"
const parentGuess = computed(
  () => game.value?.name.split(/[:\-–(]/)[0].trim() ?? "",
);
const parentId = ref<number | null>(null);
const parent = ref<AdminGame>();

const remaining = computed(() =>
  hasMore.value ? `${queue.value.length}+` : `${queue.value.length}`,
);

async function loadQueue() {
  try {
    error.value = "";
    const page = await AdminAPI.getGames({
      missing: mode.value,
      limit: PAGE_SIZE,
    });
    queue.value = page;
    hasMore.value = page.length === PAGE_SIZE;
    index.value = 0;
  } catch (e: any) {
    error.value = e.message;
  }
}

/** new game in view: who played it, and try igdb with its name (like !aigdb) */
async function loadGame(g: AdminGame | undefined) {
  igdbResults.value = undefined;
  nsfw.value = g?.own_nsfw ?? false;
  parentId.value = null;
  parent.value = undefined;
  mergeArmed.value = undefined;
  players.value = [];
  platforms.value = [];
  igdbSearch++;
  searching.value = false;
  if (!g) return;
  igdbQuery.value = g.name;
  searchIGDB();
  try {
    const stats = await Promise.all([
      TimeplayedAPI.getUsersStats({ game: g.id, limit: 5, sort: "playtime" }),
      TimeplayedAPI.getPlatformsStats({ game: g.id, limit: 10 }),
    ]);
    // skipped to another game while loading
    if (game.value?.id !== g.id) return;
    [players.value, platforms.value] = stats;
  } catch {
    // hidden games have no public stats, not a problem
  }
}

// only the newest search counts. An older one finishing late (like the automatic search
// for the previous game) would show results that don't belong to what's on screen
let igdbSearch = 0;

async function searchIGDB() {
  const q = igdbQuery.value.trim();
  if (!q) return;
  const mine = ++igdbSearch;
  try {
    error.value = "";
    searching.value = true;
    const results = await AdminAPI.searchIGDB(q);
    if (mine === igdbSearch) igdbResults.value = results;
  } catch (e: any) {
    if (mine === igdbSearch) error.value = e.message;
  } finally {
    if (mine === igdbSearch) searching.value = false;
  }
}

/** runs a change on the current game, then it's done and leaves the queue */
async function resolve(change: (id: number) => Promise<unknown>, what: string) {
  const g = game.value;
  if (!g || busy.value) return;
  try {
    busy.value = true;
    error.value = "";
    await change(g.id);
    // public pages in this tab show the new cover (children use the parents)
    clearCachedGame(g.id);
    g.children_ids.forEach(clearCachedGame);
    message.value = `${g.name}: ${what}`;
    queue.value.splice(index.value, 1);
    if (index.value >= queue.value.length) index.value = 0;
    if (queue.value.length === 0 && hasMore.value) await loadQueue();
  } catch (e: any) {
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}

/** every decision means an admin looked at the game, so it's approved too */
function approval(): AdminGamePatch {
  return { approved: true, nsfw: nsfw.value };
}

function useIGDB(igdbId: number) {
  resolve(async (id) => {
    await AdminAPI.setIGDBId(id, igdbId);
    await AdminAPI.patchGame(id, approval());
  }, `IGDB ID set to ${igdbId}`);
}

/** the full game of a demo or dlc: ours with that IGDB ID, or added from IGDB */
function useIGDBAsParent(igdbId: number) {
  resolve(async (id) => {
    let parent;
    try {
      parent = await TimeplayedAPI.getGameByIGDB(igdbId);
    } catch (e: any) {
      throw new Error(e.detail ?? `IGDB ${igdbId} not found`);
    }
    // picked by an admin, so it's looked at too
    if (!parent.approved) {
      await AdminAPI.patchGame(parent.id, { approved: true });
    }
    await AdminAPI.patchGame(id, { ...approval(), parent_id: parent.id });
    // igdb id 0 would stop it from using the parents igdb id (and cover)
    if (game.value?.igdb_id === 0) await AdminAPI.setIGDBId(id, null);
  }, `parent set to IGDB ${igdbId}`);
}

function notOnIGDB() {
  resolve(async (id) => {
    await AdminAPI.setIGDBId(id, 0);
    await AdminAPI.patchGame(id, approval());
  }, "marked as not on IGDB");
}

function notAGame() {
  resolve((id) => AdminAPI.patchGame(id, { hidden: true }), "not a game");
}

function setParent(parent: AdminGame) {
  const notOnIGDB = game.value?.igdb_id === 0;
  resolve(async (id) => {
    await AdminAPI.patchGame(id, { ...approval(), parent_id: parent.id });
    // igdb id 0 would stop it from using the parents igdb id (and cover)
    if (notOnIGDB) await AdminAPI.setIGDBId(id, null);
  }, `parent set to ${parent.name}`);
}

// a duplicate (like "warcraft ii" next to "Warcraft II"), needs a second click
const mergeArmed = ref<number>();
function mergeInto(target: AdminGame) {
  if (mergeArmed.value !== target.id) {
    mergeArmed.value = target.id;
    return;
  }
  mergeArmed.value = undefined;
  resolve(async (id) => {
    // an nsfw game makes the game it's merged into nsfw
    if (nsfw.value) await AdminAPI.patchGame(id, { nsfw: true });
    await AdminAPI.mergeGame(id, target.id);
    clearCachedGame(target.id);
  }, `merged into ${target.name}`);
}

// a pasted IGDB ID instead of a search
const typedIGDBId = computed(() => {
  const q = igdbQuery.value.trim();
  return /^\d+$/.test(q) ? parseInt(q) : null;
});

function uploadCover(file: File) {
  resolve(async (id) => {
    await AdminAPI.uploadCover(id, file);
    await AdminAPI.patchGame(id, approval());
  }, "cover uploaded");
}

function coverFromUrl(url: string) {
  resolve(async (id) => {
    await AdminAPI.coverFromUrl(id, url);
    await AdminAPI.patchGame(id, approval());
  }, "cover set");
}

function skip() {
  message.value = "";
  index.value = (index.value + 1) % queue.value.length;
}

function hasCover(g: AdminGame) {
  return !!(g.uploaded_cover || g.igdb_id || g.cover_disabled);
}

watch(game, (g) => loadGame(g));
watch(mode, () => {
  message.value = "";
  loadQueue();
});
onMounted(loadQueue);
</script>

<template>
  <div>
    <div class="btn-group mb-3" role="group">
      <button
        class="btn btn-outline-secondary"
        :class="{ active: mode === 'review' }"
        @click="mode = 'review'"
      >
        Review
      </button>
      <button
        class="btn btn-outline-secondary"
        :class="{ active: mode === 'not_on_igdb' }"
        @click="mode = 'not_on_igdb'"
      >
        Not on IGDB
      </button>
    </div>

    <div v-if="error" class="alert alert-danger">
      {{ error }}
      <a v-if="game" :href="`/admin?tab=games&id=${game.id}`" class="ms-1"
        >Open in editor</a
      >
    </div>
    <div v-if="message" class="alert alert-success py-2">{{ message }}</div>

    <div v-if="!game" class="text-body-secondary">
      {{ EMPTY_QUEUE[mode] }}
    </div>

    <div v-else class="card">
      <div class="card-header d-flex align-items-center gap-2">
        <strong class="me-auto">
          {{ game.name }}
          <span v-if="game.release_year" class="text-body-secondary"
            >({{ game.release_year }})</span
          >
        </strong>
        <span class="text-body-secondary small text-nowrap"
          >{{ index + 1 }} / {{ remaining }}</span
        >
      </div>
      <div class="card-body p-2 p-md-3">
        <div class="small mb-2">
          ID {{ game.id }} · {{ game.activity_count }} activities
          <template v-if="game.last_activity">
            · last played {{ iso8601Date(game.last_activity) }}</template
          >
          <span v-if="game.hidden" class="badge text-bg-warning"
            >not a game</span
          >
          <span v-if="!game.approved" class="badge text-bg-secondary"
            >pending</span
          >
        </div>
        <div v-if="game.aliases.length" class="small mb-2">
          Aliases: {{ game.aliases.join(", ") }}
        </div>
        <div
          v-if="platforms.length || players.length"
          class="d-flex flex-wrap align-items-center gap-1 small mb-3"
        >
          <PlatformBadge v-for="p in platforms" :key="p.id" :platform="p" />
          <span v-for="u in players" :key="u.id" class="text-body-secondary">
            · {{ u.display_name }} {{ formatDuration(u.stats.seconds) }}
          </span>
        </div>

        <div class="d-flex flex-wrap align-items-center gap-2 mb-3">
          <button class="btn btn-outline-secondary" @click="skip">Skip</button>
          <button
            v-if="mode === 'review'"
            class="btn btn-outline-primary"
            :disabled="busy"
            @click="notOnIGDB"
          >
            Not on IGDB
          </button>
          <button
            class="btn btn-outline-warning"
            :disabled="busy"
            @click="notAGame"
          >
            Not a game
          </button>
          <a
            class="btn btn-outline-secondary"
            :href="`/admin?tab=games&id=${game.id}`"
            >Editor</a
          >
          <div class="form-check ms-auto mb-0">
            <input
              id="review-nsfw"
              v-model="nsfw"
              class="form-check-input"
              type="checkbox"
            />
            <label class="form-check-label" for="review-nsfw">NSFW</label>
          </div>
        </div>

        <h6>IGDB</h6>
        <div class="input-group mb-2">
          <input
            v-model="igdbQuery"
            class="form-control"
            type="search"
            @keydown.enter.prevent="searchIGDB"
          />
          <button
            class="btn btn-outline-primary"
            :disabled="searching"
            @click="searchIGDB"
          >
            Search
          </button>
        </div>
        <div class="d-flex flex-wrap gap-3 small mb-2">
          <a
            :href="`https://www.igdb.com/search?type=1&q=${encodeURIComponent(igdbQuery)}`"
            target="_blank"
            >Search on IGDB.com</a
          >
          <a
            :href="`https://www.google.com/search?q=${encodeURIComponent('igdb ' + igdbQuery)}`"
            target="_blank"
            >Google</a
          >
        </div>
        <button
          v-if="typedIGDBId"
          class="btn btn-primary mb-3"
          :disabled="busy"
          @click="useIGDB(typedIGDBId)"
        >
          Use IGDB ID {{ typedIGDBId }}
        </button>
        <div v-if="searching" class="text-body-secondary mb-3">
          Searching...
        </div>
        <IGDBResults
          v-else-if="igdbResults"
          :results="igdbResults"
          parentButton
          class="mb-3"
          @use="useIGDB"
          @useAsParent="useIGDBAsParent"
        />

        <h6>Parent game</h6>
        <!-- keyed by game, so the next game in the queue starts with its own guess -->
        <GamePicker
          :key="game.id"
          v-model="parentId"
          admin
          :exclude="[game.id]"
          :initialQuery="parentGuess"
          placeholder="Search our games"
          class="mb-2"
          @picked="(p) => (parent = p as AdminGame)"
        />
        <div
          v-if="parent && parentId === parent.id"
          class="d-flex align-items-center gap-2 mb-3"
        >
          <div class="me-auto small text-body-secondary">
            {{ hasCover(parent) ? "Has cover" : "No cover either" }}
          </div>
          <button
            class="btn btn-outline-primary"
            :disabled="busy"
            @click="setParent(parent)"
          >
            Set as parent
          </button>
          <button
            class="btn btn-outline-danger"
            :disabled="busy"
            @click="mergeInto(parent)"
          >
            {{
              mergeArmed === parent.id
                ? `Really merge ${game.activity_count} activities?`
                : "Merge into"
            }}
          </button>
        </div>

        <h6>Upload a cover</h6>
        <AdminCoverInput :busy="busy" @file="uploadCover" @url="coverFromUrl" />
      </div>
    </div>
  </div>
</template>
