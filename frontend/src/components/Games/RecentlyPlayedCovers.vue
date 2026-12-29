<script setup lang="ts">
import { ref } from "vue";
import type { GameWithStats } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { timeAgo } from "../../utils";
import CroppedCover from "./CroppedCover.vue";

// the games everyone played last as covers, for the front page
const games = ref<GameWithStats[]>([]);

async function load() {
  games.value = await TimeplayedAPI.getGamesStats({
    // the game that was played, not its parent
    include_children: false,
    limit: 9,
    sort: "last_activity",
    order: "desc",
  });
}
load();
</script>

<template>
  <div v-if="games.length">
    <h2 class="h5">Recently played</h2>
    <!-- 3 per row, all in one row on desktop -->
    <div class="row g-2">
      <div v-for="game in games" :key="game.id" class="col-4 col-lg">
        <CroppedCover :gameId="game.id" :title="game.name" />
        <div class="small text-center text-body-secondary mt-1">
          {{ timeAgo(game.stats.last_activity ?? undefined) }}
        </div>
      </div>
    </div>
  </div>
</template>
