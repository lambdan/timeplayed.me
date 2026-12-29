<script setup lang="ts">
import { computed, ref } from "vue";
import { TimeplayedAPI } from "../../api.client";
import { useApiToken } from "../../composables/useApiToken";
import { useLiveActivity } from "../../composables/useLiveActivity";
import { useLookups } from "../../composables/useLookups";
import {
  usePreviousGames,
  type PreviousGame,
} from "../../composables/usePreviousGames";
import CroppedCover from "../Games/CroppedCover.vue";
import GameName from "../Games/GameName.vue";

// start tracking one of the previous manually tracked games again.
// once it's running, the playing banner shows it
const props = defineProps<{ games: PreviousGame[] }>();

const { token } = useApiToken();
const { liveActivity } = useLiveActivity();
const { rememberGame } = usePreviousGames();
const lookups = useLookups();

const busy = ref(false);
const error = ref("");

// without the ones that are gone (deleted, merged or hidden)
const rows = computed(() =>
  props.games.flatMap((pg) => {
    const game = lookups.game(pg.gameId);
    const platform = lookups.platform(pg.platformId);
    return game && platform ? [{ game, platform }] : [];
  }),
);

async function start(gameId: number, platformId: number) {
  if (!token.value) return;
  error.value = "";
  busy.value = true;
  try {
    liveActivity.value = await TimeplayedAPI.startLiveActivity(token.value, {
      game_id: gameId,
      platform_id: platformId,
    });
    rememberGame(gameId, platformId);
  } catch (err: any) {
    error.value =
      typeof err?.detail === "string" ? err.detail : "Starting failed";
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <div class="card border-primary h-100">
    <h2
      class="card-header d-flex align-items-center border-primary bg-primary-subtle"
    >
      Continue tracking
    </h2>
    <div class="card-body">
      <div v-if="error" class="alert alert-danger">{{ error }}</div>
      <ul class="list-group list-group-flush">
        <li
          v-for="{ game, platform } in rows"
          :key="`${game.id}-${platform.id}`"
          class="list-group-item d-flex align-items-center gap-3 px-0"
        >
          <CroppedCover
            :gameId="game.id"
            thumbnail
            class="flex-shrink-0"
            style="width: 40px"
          />
          <div class="me-auto" style="min-width: 0">
            <a
              :href="`/game/${game.id}`"
              class="d-block text-truncate link-underline link-underline-opacity-0"
              ><GameName :game="game"
            /></a>
            <small class="text-body-secondary">{{
              platform.display_name
            }}</small>
          </div>
          <button
            type="button"
            class="btn btn-primary flex-shrink-0"
            :disabled="busy || !!liveActivity"
            :title="liveActivity ? 'Already tracking a game' : undefined"
            :aria-label="`Start tracking ${game.name}`"
            @click="start(game.id, platform.id)"
          >
            <i class="bi bi-play-circle"></i> Start
          </button>
        </li>
      </ul>
    </div>
    <div class="card-footer text-end">
      <a href="/manual-tracking">Manual tracking</a>
    </div>
  </div>
</template>
