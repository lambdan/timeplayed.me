<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import UserInfoCard from "../components/UserInfoCard.vue";
import RecentActivityCard from "../components/RecentActivityCard.vue";
import TopGamesList from "../components/Games/TopGamesList.vue";
import TopPlatformsList from "../components/Platforms/TopPlatformsList.vue";
import TopListCard from "../components/Misc/TopListCard.vue";
import PlaytimeCharts from "../components/Charts/PlaytimeCharts.vue";
import PlaytimeHeatmap from "../components/Charts/PlaytimeHeatmap.vue";
import type { UserWithStats } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import { usePageTitle } from "../composables/usePageTitle";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";

const route = useRoute();
const setTitle = usePageTitle();
// visitors only get the totals and the heatmap, not what they played
const { authenticatedUser, loadingAuthenticatedUser } = useAuthenticatedUser();
const user = ref<UserWithStats>();
// also private users, to everyone but themselves
const notFound = ref(false);
// their own profile says why they're missing in everyone's stats
const ownPermissions = computed(() => {
  if (authenticatedUser.value?.id !== user.value?.id) return [];
  return authenticatedUser.value?.permissions ?? [];
});

onMounted(async () => {
  const userId = parseInt(route.params.id as string);
  try {
    user.value = await TimeplayedAPI.getUserStats(userId);
  } catch {
    notFound.value = true;
    return;
  }
  setTitle(`${user.value.display_name} playtime`);
});
</script>

<template>
  <p v-if="notFound" class="text-center">User not found</p>
  <div v-else-if="!user || loadingAuthenticatedUser" class="text-center">
    <div class="spinner-border" role="status"></div>
  </div>

  <template v-else>
    <div class="row g-4">
      <div v-if="ownPermissions.includes('quarantined')" class="col-12">
        <div class="alert alert-warning mb-0">
          You have been quarantined by an admin, likely due to unrealistic
          stats. Only you can see your profile, and you're not included in
          everyone's stats. Contact an admin if you believe this is a mistake.
        </div>
      </div>
      <div v-else-if="ownPermissions.includes('private')" class="col-12">
        <div class="alert alert-secondary mb-0">
          <i class="bi bi-lock-fill"></i> Your account is private. Only you can
          see your profile, and you're not included in everyone's stats. You can
          change it in <a href="/settings" class="alert-link">Settings</a>.
        </div>
      </div>

      <div class="col-12">
        <UserInfoCard :user="user" />
      </div>

      <div class="col-12">
        <PlaytimeHeatmap :user="user" />
      </div>

      <div v-if="authenticatedUser" class="col-12">
        <RecentActivityCard :user="user" :limit="12" />
      </div>
      <div v-if="authenticatedUser" class="col-12">
        <TopListCard
          title="Top games"
          datePicker
          :allHref="`/user/${user.id}/games`"
          allLabel="All games"
          v-slot="{ after, before }"
        >
          <TopGamesList
            :user="user"
            :after="after"
            :before="before"
            :limit="10"
            bars
          />
        </TopListCard>
      </div>
      <div v-if="authenticatedUser" class="col-12">
        <TopListCard
          title="Top platforms"
          datePicker
          :allHref="`/user/${user.id}/platforms`"
          allLabel="All platforms"
          v-slot="{ after, before }"
        >
          <TopPlatformsList
            :user="user"
            :after="after"
            :before="before"
            :limit="10"
            bars
          />
        </TopListCard>
      </div>
      <div v-if="authenticatedUser" class="col-12">
        <PlaytimeCharts :user="user" />
      </div>
    </div>
  </template>
</template>
