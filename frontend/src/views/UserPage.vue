<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import UserInfoCard from "../components/UserInfoCard.vue";
import RecentActivityCard from "../components/RecentActivityCard.vue";
import TopGamesList from "../components/Games/TopGamesList.vue";
import TopPlatformsList from "../components/Platforms/TopPlatformsList.vue";
import DateRangerPicker from "../components/Misc/DateRangerPicker.vue";
import PlaytimeCharts from "../components/Charts/PlaytimeCharts.vue";
import PlaytimeHeatmap from "../components/Charts/PlaytimeHeatmap.vue";
import type { UserWithStats } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import { usePageTitle } from "../composables/usePageTitle";
import { themeColor } from "../pageTheme";
import { usePageColors } from "../composables/usePageColors";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";

const route = useRoute();
const setTitle = usePageTitle();
// visitors only get the totals and the heatmap, not what they played
const { authenticatedUser, loadingAuthenticatedUser } = useAuthenticatedUser();
const user = ref<UserWithStats>();
// also private users, to everyone but themselves
const notFound = ref(false);
// date range for the top lists, set by their picker
const topAfter = ref<Date>();
const topBefore = ref<Date>();
// lists wait for the pickers first range
const topReady = ref(false);
// the user's colors, the default page if they have none
usePageColors(() => {
  if (notFound.value) return null;
  if (!user.value) return undefined;
  if (!user.value.color_primary) return null;
  return {
    primary: themeColor(user.value.color_primary),
    secondary: themeColor(user.value.color_secondary),
  };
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
        <!-- one card, the picker applies to everything in it -->
        <div class="card">
          <h2 class="card-header">Top lists</h2>
          <div class="card-body">
            <DateRangerPicker
              storageKey="top"
              :relativeMillis="-1"
              @updated:both="
                ({ before, after }) => {
                  topBefore = before;
                  topAfter = after;
                  topReady = true;
                }
              "
            />
            <div v-if="topReady" class="row g-4">
              <div class="col-lg">
                <TopGamesList
                  :user="user"
                  :after="topAfter"
                  :before="topBefore"
                  :limit="10"
                />
              </div>
              <div class="col-lg">
                <TopPlatformsList
                  :user="user"
                  :after="topAfter"
                  :before="topBefore"
                  :limit="10"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
      <div v-if="authenticatedUser" class="col-12">
        <PlaytimeCharts :user="user" />
      </div>
    </div>
  </template>
</template>
