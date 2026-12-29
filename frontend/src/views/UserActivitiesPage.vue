<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import RecentActivityCard from "../components/RecentActivityCard.vue";
import UserSubPage from "../components/Users/UserSubPage.vue";
import type { Game, Platform } from "../api.models";
import { TimeplayedAPI } from "../api.client";

// all of a user's activities. ?game=1 or ?platform=1 is only that one, with its children
// like on its page
const route = useRoute();
const game = ref<Game>();
const platform = ref<Platform>();
const loading = ref(true);
const notFound = ref(false);

onMounted(async () => {
  try {
    if (route.query.game) {
      game.value = await TimeplayedAPI.getGame(Number(route.query.game));
    }
    if (route.query.platform) {
      platform.value = await TimeplayedAPI.getPlatform(
        Number(route.query.platform),
      );
    }
  } catch {
    notFound.value = true;
  } finally {
    loading.value = false;
  }
});

function title() {
  const names = [game.value?.name, platform.value?.display_name];
  return ["Activity", ...names.filter((name) => name)].join(": ");
}
</script>

<template>
  <UserSubPage what="activities" v-slot="{ user }">
    <p v-if="notFound" class="text-center">Game or platform not found</p>
    <RecentActivityCard
      v-else-if="!loading"
      :title="title()"
      :user="user"
      :game="game"
      :includeChildren="true"
      :platform="platform"
      :includeChildPlatforms="true"
      :showDateRange="true"
    />
  </UserSubPage>
</template>
