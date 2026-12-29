<script setup lang="ts">
import { ref } from "vue";
import type { TrendingGame } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import FamilyRowName from "./FamilyRowName.vue";

// the games with the biggest rise in players, compared to as many days before. Looks like TopList
const props = defineProps<{ days: number; limit: number }>();

const games = ref<TrendingGame[]>();
TimeplayedAPI.getTrendingGames(props.days, props.limit).then((g) => {
  games.value = g;
});
</script>

<template>
  <div v-if="!games" class="text-center">
    <div class="spinner-border spinner-border-sm" role="status"></div>
  </div>
  <p v-else-if="!games.length" class="text-body-secondary text-center mb-0">
    Nothing trending
  </p>
  <table v-else class="table table-sm table-hover align-middle mb-0">
    <tbody>
      <tr v-for="(game, i) in games" :key="game.id">
        <td class="text-body-secondary" style="width: 1%">{{ i + 1 }}</td>
        <!-- same height as the rows of TopList -->
        <td style="height: 50px">
          <FamilyRowName kind="games" :row="game" :expanded="false" flat />
        </td>
        <td
          class="text-end text-nowrap"
          :title="`${game.stats.user_count} players, ${game.previous_user_count} in the ${days} days before`"
        >
          {{ game.previous_user_count }}
          <i class="bi bi-arrow-right text-success" aria-label="to"></i>
          {{ game.stats.user_count }}
        </td>
      </tr>
    </tbody>
  </table>
</template>
