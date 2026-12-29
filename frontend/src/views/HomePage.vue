<script setup lang="ts">
import { computed } from "vue";
import AdminReviewBanner from "../components/Admin/AdminReviewBanner.vue";
import ContinueTracking from "../components/Home/ContinueTracking.vue";
import RecentlyPlayed from "../components/Home/RecentlyPlayed.vue";
import VisitorIntro from "../components/Home/VisitorIntro.vue";
import Welcome from "../components/Home/Welcome.vue";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import { usePreviousGames } from "../composables/usePreviousGames";
import { useRecaps } from "../composables/useRecaps";

const MAX_CONTINUE_GAMES = 6;

const { announced, dismissAnnouncement } = useRecaps();
const { authenticatedUser, isAdmin, loadingAuthenticatedUser } =
  useAuthenticatedUser();

const { previousGames } = usePreviousGames();
const continueGames = computed(() => {
  if (!authenticatedUser.value?.permissions.includes("manual_activity")) {
    return [];
  }
  return previousGames.value.slice(0, MAX_CONTINUE_GAMES);
});
</script>

<template>
  <div class="row g-4">
    <AdminReviewBanner v-if="isAdmin" class="col-12" />

    <!-- waits for the logged in user, visitors get another page -->
    <template v-if="!loadingAuthenticatedUser">
      <template v-if="authenticatedUser">
        <div v-if="announced" class="col-12">
          <div class="alert alert-success alert-dismissible mb-0">
            <i class="bi bi-calendar-check"></i> {{ announced.year }} recaps are
            out:
            <a
              :href="`/user/${authenticatedUser.id}/recap/${announced.year}`"
              class="alert-link"
              >see yours</a
            >
            <button
              type="button"
              class="btn-close"
              aria-label="Close"
              @click="dismissAnnouncement"
            ></button>
          </div>
        </div>
        <div class="col-12">
          <Welcome :user="authenticatedUser" />
        </div>
        <div class="col-12">
          <RecentlyPlayed :user="authenticatedUser" />
        </div>
        <div v-if="continueGames.length" class="col-12">
          <ContinueTracking :games="continueGames" />
        </div>
      </template>

      <div v-else class="col-12">
        <VisitorIntro />
      </div>
    </template>
  </div>
</template>
