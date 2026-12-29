<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import GameCover from "./Games/GameCover.vue";
import GameName from "./Games/GameName.vue";
import AdminEditLink from "./Misc/AdminEditLink.vue";
import type { Game, GameWithStats } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import GameAliases from "./Games/GameAliases.vue";
import InfoStatTiles from "./Misc/InfoStatTiles.vue";
import PlaytimeHeatmap from "./Charts/PlaytimeHeatmap.vue";
import GameIds from "./Games/GameIds.vue";

const props = defineProps<{
  game: GameWithStats;
  /** the numbers to show instead of the game's own, like with its child games */
  stats?: GameWithStats["stats"];
  /** also its child games in the heatmap */
  includeChildren?: boolean;
}>();
const parent = ref<Game>();

const stats = computed(() => props.stats ?? props.game.stats);
const counts = computed(() => [
  { label: "Users", value: stats.value.user_count },
  { label: "Platforms", value: stats.value.platform_count },
]);

onMounted(async () => {
  if (props.game.parent_id) {
    parent.value = await TimeplayedAPI.getGame(props.game.parent_id);
  }
});
</script>

<template>
  <div class="card">
    <h1 class="card-header d-flex align-items-center gap-2">
      <div class="me-auto">
        <GameName :game="game" />
        <span class="text-muted" v-if="game.release_year">
          ({{ game.release_year }})
        </span>
        <span class="text-muted d-block" style="font-size: 0.5em" v-if="parent">
          Counted in
          <a :href="'/game/' + parent.id"><GameName :game="parent" /></a>
        </span>
      </div>
      <AdminEditLink tab="games" :id="game.id" />
    </h1>
    <div class="card-body">
      <div v-if="!game.approved" class="alert alert-secondary">
        This game is pending approval by an admin
      </div>
      <div class="row g-3">
        <div class="col-12 col-sm-auto text-center">
          <GameCover
            :gameId="game.id"
            :clickable="false"
            :maxHeight="300"
            :showCredits="true"
          />
        </div>
        <div class="col">
          <InfoStatTiles :stats="stats" :counts="counts" />
          <GameAliases :game="game" class="mt-2" />
        </div>
      </div>
      <PlaytimeHeatmap
        class="mt-3"
        :game="game"
        :includeChildren="includeChildren"
      />
    </div>
    <GameIds
      :game="game"
      class="card-footer border-0 bg-transparent pt-0 text-center small text-muted"
    />
  </div>
</template>
