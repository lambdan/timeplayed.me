<script setup lang="ts">
import { onMounted, ref } from "vue";
import { AdminAPI } from "../../admin.client";

// under the navbar like the playing banner, but scrolls away
const games = ref(0);

onMounted(async () => {
  try {
    games.value = (await AdminAPI.getReviewCounts()).games;
  } catch (e) {
    console.error("Error getting review counts", e);
  }
});
</script>

<template>
  <div
    v-if="games"
    class="bg-warning-subtle border-bottom border-warning-subtle"
  >
    <div class="container py-1">
      <i class="bi bi-hourglass-split"></i> To review:
      <a href="/admin?tab=covers"
        >{{ games }} {{ games === 1 ? "game" : "games" }}</a
      >
    </div>
  </div>
</template>
