<script setup lang="ts">
import { ref } from "vue";
import type { GameWithStats, User } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { timeAgo } from "../../utils";
import CroppedCover from "../Games/CroppedCover.vue";
import GameName from "../Games/GameName.vue";

// the games the logged in user played last, newest first
const props = defineProps<{ user: User }>();

const MAX_GAMES = 6;

const games = ref<GameWithStats[]>();

async function load() {
  games.value = await TimeplayedAPI.getGamesStats({
    user: props.user.id,
    // counted in their parent, children often have the same cover
    include_children: true,
    sort: "last_activity",
    order: "desc",
    limit: MAX_GAMES,
  });
}
load();
</script>

<template>
  <div>
    <div class="d-flex align-items-baseline justify-content-between">
      <h2 class="h4">Recently played</h2>
      <a :href="`/user/${user.id}`">Your profile</a>
    </div>
    <div v-if="!games" class="text-center">
      <div class="spinner-border spinner-border-sm" role="status"></div>
    </div>
    <p v-else-if="!games.length" class="text-body-secondary mb-0">
      Nothing played
    </p>
    <div v-else class="row row-cols-3 row-cols-lg-6 g-3">
      <div v-for="game in games" :key="game.id">
        <CroppedCover :gameId="game.id" />
        <div class="small text-truncate mt-1" :title="game.name">
          <GameName :game="game" />
        </div>
        <div class="small text-body-secondary">
          {{ timeAgo(game.stats.last_activity ?? undefined) }}
        </div>
      </div>
    </div>
  </div>
</template>
