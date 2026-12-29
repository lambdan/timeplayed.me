<script setup lang="ts">
import { ref } from "vue";
import type { GameWithStats } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { useNsfw } from "../../composables/useNsfw";
import { formatDuration } from "../../utils";
import { playedFamilyRow } from "../../utils.family";
import CroppedCover from "./CroppedCover.vue";

// everyone's most played games lately as covers, for visitors
const MONTH_MS = 30 * 24 * 60 * 60 * 1000;

const { gameName } = useNsfw();
const games = ref<GameWithStats[]>([]);

async function load() {
  const range = { after: Date.now() - MONTH_MS };
  const data = await TimeplayedAPI.getGamesStats({
    ...range,
    include_children: true,
    limit: 9,
    sort: "playtime",
    order: "desc",
  });
  // the child game's cover when it's the only one played, like in the lists
  const rows = await Promise.all(
    data.map((game) => playedFamilyRow(game, range).catch(() => ({ game }))),
  );
  games.value = rows.map((row) => row.game);
}
load();
</script>

<template>
  <div v-if="games.length">
    <h2 class="h5">Most played last 30 days</h2>
    <!-- 3 per row, all in one row on desktop -->
    <div class="row g-2">
      <div v-for="game in games" :key="game.id" class="col-4 col-lg">
        <CroppedCover :gameId="game.id" :title="gameName(game)" />
        <div class="small text-center mt-1">
          <div class="fw-semibold">
            {{ formatDuration(game.stats.seconds) }}
          </div>
          <div class="text-body-secondary">
            {{ game.stats.user_count }}
            {{ game.stats.user_count === 1 ? "player" : "players" }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
