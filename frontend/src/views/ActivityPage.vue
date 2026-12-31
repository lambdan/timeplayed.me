<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { usePageTitle } from "../composables/usePageTitle";
import DurationBadge from "../components/Badges/DurationBadge.vue";
import GameCover from "../components/Games/GameCover.vue";
import GameName from "../components/Games/GameName.vue";
import GamePicker from "../components/Games/GamePicker.vue";
import AdminEditLink from "../components/Misc/AdminEditLink.vue";
import { useApiToken } from "../composables/useApiToken";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import type { Activity, Game, Platform, User } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import { MIN_SECONDS } from "../globals";
import LoginPrompt from "../components/Misc/LoginPrompt.vue";
import CalendarBasic from "../components/CalendarBasic.vue";

const route = useRoute();
const setTitle = usePageTitle();
const { token } = useApiToken();
const { authenticatedUser, waitForAuthenticatedUser } = useAuthenticatedUser();
const needsLogin = ref(false);
const activity = ref<Activity>();
const user = ref<User>();
const game = ref<Game>();
const platform = ref<Platform>();
const error = ref("");
const deleteArmed = ref(false);
// changing the platform, for the owner
const platforms = ref<Platform[]>([]);
const newPlatformId = ref<number>();
const savingPlatform = ref(false);
const editingPlatform = ref(false);
// changing the game, for the owner (like an emulator to the actual game)
const newGameId = ref<number | null>(null);
const newGame = ref<Game>();
const savingGame = ref(false);
const editingGame = ref(false);
// making it shorter, for the owner
const newHours = ref<number | string>(0);
const newMinutes = ref<number | string>(0);
const newSeconds = ref<number | string>(0);
const cut = ref<"start" | "end">("end");
const savingDuration = ref(false);
const editingDuration = ref(false);
const deleting = ref(false);
const deleted = ref(false);

/** the owner can delete it or make it shorter */
function isOwnActivity() {
  return (
    !!token.value &&
    !!activity.value &&
    !!authenticatedUser.value &&
    authenticatedUser.value.id === activity.value.user_id
  );
}

/** changing the game or platform needs manual_activity too (the backend checks it) */
function canEditActivity() {
  return (
    isOwnActivity() &&
    !!authenticatedUser.value?.permissions.includes("manual_activity")
  );
}

async function loadPlatforms() {
  const all: Platform[] = [];
  while (true) {
    const page = await TimeplayedAPI.getPlatforms({
      offset: all.length,
      limit: 100,
    });
    all.push(...page);
    if (page.length < 100) break;
  }
  platforms.value = all.sort((a, b) =>
    a.display_name.localeCompare(b.display_name),
  );
}

async function changePlatform() {
  if (!token.value || !activity.value || !newPlatformId.value) return;
  savingPlatform.value = true;
  error.value = "";
  try {
    activity.value = await TimeplayedAPI.patchActivity(
      token.value,
      activity.value.id,
      { platform_id: newPlatformId.value },
    );
    platform.value = platforms.value.find(
      (p) => p.id === activity.value!.platform_id,
    );
    editingPlatform.value = false;
  } catch (e: any) {
    error.value = e?.detail || "Changing the platform failed.";
  } finally {
    savingPlatform.value = false;
  }
}

async function changeGame() {
  if (!token.value || !activity.value || !newGameId.value) return;
  savingGame.value = true;
  error.value = "";
  try {
    activity.value = await TimeplayedAPI.patchActivity(
      token.value,
      activity.value.id,
      { game_id: newGameId.value },
    );
    game.value =
      newGame.value?.id === activity.value.game_id
        ? newGame.value
        : await TimeplayedAPI.getGame(activity.value.game_id);
    editingGame.value = false;
  } catch (e: any) {
    error.value = e?.detail || "Changing the game failed.";
  } finally {
    savingGame.value = false;
  }
}

// emptied number inputs are ""
const newDuration = computed(() =>
  Math.round(
    (Number(newHours.value) || 0) * 3600 +
      (Number(newMinutes.value) || 0) * 60 +
      (Number(newSeconds.value) || 0),
  ),
);

const canSaveDuration = computed(
  () =>
    !!activity.value &&
    newDuration.value >= MIN_SECONDS &&
    newDuration.value < activity.value.seconds,
);

function editDuration() {
  const seconds = activity.value?.seconds ?? 0;
  newHours.value = Math.floor(seconds / 3600);
  newMinutes.value = Math.floor((seconds % 3600) / 60);
  newSeconds.value = seconds % 60;
  cut.value = "end";
  editingDuration.value = true;
}

async function changeDuration() {
  if (!token.value || !activity.value || !canSaveDuration.value) return;
  savingDuration.value = true;
  error.value = "";
  try {
    activity.value = await TimeplayedAPI.patchActivity(
      token.value,
      activity.value.id,
      { seconds: newDuration.value, cut: cut.value },
    );
    editingDuration.value = false;
  } catch (e: any) {
    error.value = e?.detail || "Changing the duration failed.";
  } finally {
    savingDuration.value = false;
  }
}

function editGame() {
  newGameId.value = activity.value?.game_id ?? null;
  editingGame.value = true;
}

// the pen next to the platform, only the owner sees it
async function editPlatform() {
  newPlatformId.value = activity.value?.platform_id;
  editingPlatform.value = true;
  if (platforms.value.length === 0) {
    await loadPlatforms();
  }
}

async function deleteCurrentActivity() {
  const currentToken = token.value;
  if (!activity.value || !currentToken || !isOwnActivity() || deleting.value) {
    return;
  }

  if (!deleteArmed.value) {
    deleteArmed.value = true;
    return;
  }

  try {
    deleting.value = true;
    error.value = "";
    await TimeplayedAPI.deleteActivity(currentToken, activity.value.id);
    deleted.value = true;
  } catch (e: any) {
    error.value = e?.message || e?.detail || "Failed to delete activity.";
  } finally {
    deleting.value = false;
    deleteArmed.value = false;
  }
}

onMounted(async () => {
  await waitForAuthenticatedUser();
  if (!authenticatedUser.value) {
    needsLogin.value = true;
    return;
  }
  try {
    const activityId = parseInt(route.params.id as string);
    activity.value = await TimeplayedAPI.getActivity(activityId);
    if (activity.value && activity.value.user_id && activity.value.game_id) {
      user.value = await TimeplayedAPI.getUser(activity.value.user_id);
      game.value = await TimeplayedAPI.getGame(activity.value.game_id);
      platform.value = await TimeplayedAPI.getPlatform(
        activity.value.platform_id,
      );

      setTitle(`Activity ${activity.value.id}`);
    }
  } catch (e: any) {
    error.value = e.detail || JSON.stringify(e) || "Error";
  }
});
</script>

<template>
  <LoginPrompt v-if="needsLogin" />
  <div v-else-if="activity && !deleted">
    <div class="card">
      <h1 class="card-header d-flex align-items-center gap-2">
        <span class="me-auto">#{{ activity.id }}</span>
        <button
          v-if="isOwnActivity()"
          class="btn btn-sm"
          :class="deleteArmed ? 'btn-danger' : 'btn-outline-danger'"
          :disabled="deleting"
          title="Delete activity"
          @click="deleteCurrentActivity"
        >
          <i class="bi bi-trash"></i>
          <template v-if="deleting"> Deleting...</template>
          <template v-else-if="deleteArmed"> Click again to delete</template>
        </button>
        <AdminEditLink tab="activities" :id="activity.id" />
      </h1>
      <div class="card-body">
        <div v-if="activity.hidden" class="alert alert-warning">
          <i class="bi bi-eye-slash"></i> This activity is hidden and not
          included in stats
        </div>
        <div class="row g-3">
          <div class="col-12 col-sm-auto text-center">
            <!-- keyed so a changed game loads its cover -->
            <GameCover
              :key="activity.game_id"
              :gameId="activity.game_id"
              :maxHeight="200"
            />
          </div>
          <div class="col">
            <table class="table table-sm mb-0 align-middle">
              <tbody>
                <tr>
                  <!-- width 1%: only as wide as the labels -->
                  <th class="text-nowrap pe-4" style="width: 1%">Duration</th>
                  <td>
                    <div v-if="editingDuration">
                      <div class="d-flex flex-column flex-md-row gap-2 mb-2">
                        <div class="input-group input-group-sm">
                          <input
                            v-model="newHours"
                            type="number"
                            inputmode="numeric"
                            min="0"
                            class="form-control"
                            aria-label="Hours"
                          />
                          <span class="input-group-text">h</span>
                        </div>
                        <div class="input-group input-group-sm">
                          <input
                            v-model="newMinutes"
                            type="number"
                            inputmode="numeric"
                            min="0"
                            max="59"
                            class="form-control"
                            aria-label="Minutes"
                          />
                          <span class="input-group-text">m</span>
                        </div>
                        <div class="input-group input-group-sm">
                          <input
                            v-model="newSeconds"
                            type="number"
                            inputmode="numeric"
                            min="0"
                            max="59"
                            class="form-control"
                            aria-label="Seconds"
                          />
                          <span class="input-group-text">s</span>
                        </div>
                      </div>
                      <select
                        v-model="cut"
                        class="form-select form-select-sm mb-2"
                        aria-label="Where to remove the time"
                      >
                        <option value="end">End earlier</option>
                        <option value="start">Start later</option>
                      </select>
                      <div class="d-flex gap-2">
                        <button
                          class="btn btn-sm btn-primary"
                          :disabled="savingDuration || !canSaveDuration"
                          @click="changeDuration"
                        >
                          {{ savingDuration ? "Saving..." : "Save" }}
                        </button>
                        <button
                          class="btn btn-sm btn-outline-secondary"
                          :disabled="savingDuration"
                          @click="editingDuration = false"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                    <div v-else class="d-flex align-items-center gap-2">
                      <span
                        class="me-auto"
                        :title="activity.seconds + ' seconds'"
                        ><DurationBadge :seconds="activity.seconds"
                      /></span>
                      <button
                        v-if="isOwnActivity() && activity.seconds > MIN_SECONDS"
                        class="btn btn-sm btn-outline-primary"
                        title="Reduce duration"
                        aria-label="Reduce duration"
                        @click="editDuration"
                      >
                        <i class="bi bi-pencil"></i>
                      </button>
                    </div>
                  </td>
                </tr>
                <tr>
                  <th class="text-nowrap pe-4">Started</th>
                  <td>
                    <!-- keyed so a changed duration updates it -->
                    <CalendarBasic
                      :key="activity.started"
                      :date="activity.started"
                      :absolute="true"
                    />
                  </td>
                </tr>
                <tr>
                  <th class="text-nowrap pe-4">Ended</th>
                  <td>
                    <CalendarBasic
                      :key="activity.ended"
                      :date="activity.ended"
                      :absolute="true"
                    />
                  </td>
                </tr>
                <tr>
                  <th class="text-nowrap pe-4">Game</th>
                  <td>
                    <div v-if="editingGame">
                      <GamePicker
                        v-model="newGameId"
                        size="sm"
                        class="mb-2"
                        @picked="(g) => (newGame = g as Game)"
                      />
                      <div class="d-flex gap-2">
                        <button
                          class="btn btn-sm btn-primary"
                          :disabled="
                            savingGame ||
                            !newGameId ||
                            newGameId === activity.game_id
                          "
                          @click="changeGame"
                        >
                          {{ savingGame ? "Saving..." : "Save" }}
                        </button>
                        <button
                          class="btn btn-sm btn-outline-secondary"
                          :disabled="savingGame"
                          @click="editingGame = false"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                    <div v-else class="d-flex align-items-center gap-2">
                      <!-- a hidden game has no page -->
                      <span v-if="game && activity.hidden" class="me-auto"
                        ><GameName :game="game"
                      /></span>
                      <a
                        :href="'/game/' + activity.game_id"
                        v-else-if="game"
                        class="me-auto link-underline link-underline-opacity-0"
                        ><GameName :game="game"
                      /></a>
                      <span v-else class="me-auto">Loading...</span>
                      <button
                        v-if="canEditActivity()"
                        class="btn btn-sm btn-outline-primary"
                        title="Change game"
                        aria-label="Change game"
                        @click="editGame"
                      >
                        <i class="bi bi-pencil"></i>
                      </button>
                    </div>
                  </td>
                </tr>
                <tr>
                  <th class="text-nowrap pe-4">Platform</th>
                  <td>
                    <div
                      v-if="editingPlatform"
                      class="d-flex flex-wrap gap-2 align-items-center"
                    >
                      <select
                        v-model="newPlatformId"
                        class="form-select form-select-sm w-100"
                        aria-label="Platform"
                      >
                        <option
                          v-for="p in platforms"
                          :key="p.id"
                          :value="p.id"
                        >
                          {{ p.display_name }}
                        </option>
                      </select>
                      <button
                        class="btn btn-sm btn-primary"
                        :disabled="
                          savingPlatform ||
                          newPlatformId === activity.platform_id
                        "
                        @click="changePlatform"
                      >
                        {{ savingPlatform ? "Saving..." : "Save" }}
                      </button>
                      <button
                        class="btn btn-sm btn-outline-secondary"
                        :disabled="savingPlatform"
                        @click="editingPlatform = false"
                      >
                        Cancel
                      </button>
                    </div>
                    <div v-else class="d-flex align-items-center gap-2">
                      <a
                        v-if="platform"
                        :href="'/platform/' + activity.platform_id"
                        class="me-auto link-underline link-underline-opacity-0"
                        >{{ platform.display_name }}</a
                      >
                      <span v-else class="me-auto">Loading...</span>
                      <button
                        v-if="canEditActivity()"
                        class="btn btn-sm btn-outline-primary"
                        title="Change platform"
                        aria-label="Change platform"
                        @click="editPlatform"
                      >
                        <i class="bi bi-pencil"></i>
                      </button>
                    </div>
                  </td>
                </tr>
                <tr>
                  <th class="text-nowrap pe-4">Player</th>
                  <td>
                    <a
                      :href="'/user/' + user.id"
                      v-if="user"
                      class="link-underline link-underline-opacity-0"
                      >{{ user.name }}</a
                    >
                    <span v-else>Loading...</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </div>
  <div v-else-if="deleted" class="alert alert-success">Activity deleted.</div>
  <div v-if="error">
    <p class="text-muted">{{ error }}</p>
  </div>
</template>
