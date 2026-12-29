<script setup lang="ts">
import { ref } from "vue";
import type { GameWithStats } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { playedFamilyRows } from "../../utils.family";
import CroppedCover from "./CroppedCover.vue";

// the first games of everyone's list as covers, for the front page. The slot is the text under each
const props = defineProps<{
  title: string;
  sort: "playtime" | "last_activity";
  /** only what was played after this timestamp */
  after?: number;
}>();

const games = ref<GameWithStats[]>([]);

async function load() {
  const range = { after: props.after };
  const data = await TimeplayedAPI.getGamesStats({
    ...range,
    include_children: true,
    limit: 9,
    sort: props.sort,
    order: "desc",
  });
  // the child game's cover when it's the only one played, like in the lists
  const shown = await playedFamilyRows("games", data, range);
  games.value = shown.map((s) => s.row);
}
load();
</script>

<template>
  <div v-if="games.length">
    <h2 class="h5">{{ title }}</h2>
    <!-- 3 per row, all in one row on desktop -->
    <div class="row g-2">
      <div v-for="game in games" :key="game.id" class="col-4 col-lg">
        <CroppedCover :gameId="game.id" :title="game.name" />
        <div class="small text-center mt-1">
          <slot :game="game" />
        </div>
      </div>
    </div>
  </div>
</template>
