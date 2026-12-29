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
  <div v-if="rows.length">
    <div class="d-flex align-items-baseline justify-content-between">
      <h2 class="h4">Continue tracking</h2>
      <a href="/manual-tracking">Manual tracking</a>
    </div>
    <div v-if="error" class="alert alert-danger">{{ error }}</div>
    <div class="row row-cols-3 row-cols-lg-6 g-3">
      <div
        v-for="{ game, platform } in rows"
        :key="`${game.id}-${platform.id}`"
      >
        <CroppedCover :gameId="game.id" />
        <div class="small text-truncate mt-1" :title="game.name">
          <GameName :game="game" />
        </div>
        <div
          class="small text-body-secondary text-truncate"
          :title="platform.display_name"
        >
          {{ platform.display_name }}
        </div>
        <button
          type="button"
          class="btn btn-primary w-100 mt-2"
          :disabled="busy || !!liveActivity"
          :title="liveActivity ? 'Already tracking a game' : undefined"
          :aria-label="`Start tracking ${game.name}`"
          @click="start(game.id, platform.id)"
        >
          <i class="bi bi-play-circle"></i> Start
        </button>
      </div>
    </div>
  </div>
</template>
