<script setup lang="ts">
import { ref } from "vue";
import type { GameWithStats } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { timeAgo } from "../../utils";
import FamilyRowName from "./FamilyRowName.vue";

// the games someone played last, newest first. Never says who. Looks like TopList
const props = defineProps<{ limit: number }>();

const games = ref<GameWithStats[]>();
TimeplayedAPI.getGamesStats({
  // counted in their parent
  include_children: true,
  sort: "last_activity",
  order: "desc",
  limit: props.limit,
}).then((g) => {
  // the ones never played come last, quarantined users can get some
  games.value = g.filter((game) => game.stats.last_activity);
});
</script>

<template>
  <div v-if="!games" class="text-center">
    <div class="spinner-border spinner-border-sm" role="status"></div>
  </div>
  <p v-else-if="!games.length" class="text-body-secondary text-center mb-0">
    Nothing played
  </p>
  <table v-else class="table table-sm table-hover align-middle mb-0">
    <tbody>
      <tr v-for="game in games" :key="game.id">
        <!-- same height as the rows of TopList -->
        <td style="height: 50px">
          <FamilyRowName kind="games" :row="game" :expanded="false" flat />
        </td>
        <td class="text-end text-nowrap text-body-secondary">
          {{ timeAgo(game.stats.last_activity ?? undefined) }}
        </td>
      </tr>
    </tbody>
  </table>
</template>
