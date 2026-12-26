<script setup lang="ts">
import { onMounted, ref } from "vue";
import { AdminAPI } from "../../admin.client";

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
  <div v-if="games">
    <div class="alert alert-warning mb-0">
      <i class="bi bi-hourglass-split"></i> To review:
      <a href="/admin?tab=covers" class="alert-link"
        >{{ games }} {{ games === 1 ? "game" : "games" }}</a
      >
    </div>
  </div>
</template>
