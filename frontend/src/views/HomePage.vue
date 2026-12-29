<script setup lang="ts">
import { ref, watch } from "vue";
import RecentActivityCard from "../components/RecentActivityCard.vue";
import TopGamesCovers from "../components/Games/TopGamesCovers.vue";
import TopGamesList from "../components/Games/TopGamesList.vue";
import TopPlatformsList from "../components/Platforms/TopPlatformsList.vue";
import StatsNumbersCard from "../components/Stats/StatsNumbersCard.vue";
import AdminReviewBanner from "../components/Admin/AdminReviewBanner.vue";
import DateRangerPicker from "../components/Misc/DateRangerPicker.vue";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import { TimeplayedAPI } from "../api.client";
import { toDays, type DaySeconds } from "../utils.stats";
import { useRecaps } from "../composables/useRecaps";

const { announced, dismissAnnouncement } = useRecaps();
const { authenticatedUser, isAdmin, loadingAuthenticatedUser } =
  useAuthenticatedUser();
// date range for the most played lists, set by their picker
const topAfter = ref<Date>();
const topBefore = ref<Date>();
// lists wait for the pickers first range, otherwise they'd fetch all time first
const topReady = ref(false);

// for the stats card
const days = ref<DaySeconds[]>();
watch(
  [loadingAuthenticatedUser, () => authenticatedUser.value?.id],
  async ([loading, user]) => {
    days.value = undefined;
    if (loading || !user) return;
    const byDay = await TimeplayedAPI.getChartsPlaytimeByDay({ user });
    // logged out meanwhile
    if (user !== authenticatedUser.value?.id) return;
    days.value = toDays(byDay);
  },
  { immediate: true },
);
</script>

<template>
  <div class="row g-4">
    <AdminReviewBanner v-if="isAdmin" class="col-12" />

    <!-- waits for the logged in user, so it doesn't flash the logged out page.
         logged in it's their own stats, visitors get what the site is and the most played covers -->
    <template v-if="!loadingAuthenticatedUser">
      <!-- logged in users know what the site is, the Discord link is in their navbar menu -->
      <template v-if="!authenticatedUser">
        <div class="col-md-7 col-lg-12">
          <p class="lead">
            Track your playtime across all your games, on any platform.
          </p>
          <ul>
            <li>
              PC and <a href="/help#consoles">some consoles</a> can be tracked
              automatically using Discord
            </li>
            <li>
              Everything else can be tracked
              <a href="/manual-tracking">manually</a>
            </li>
            <li>
              You can also build your own tracking with the
              <a href="/help#api-section">API</a>
            </li>
          </ul>
          <p>
            To get started, join the Discord server. If you have Discord
            activity sharing enabled, your playtime will automatically start
            showing up here (<a href="/help#what-is-tracked">more info</a>).
          </p>
          <p>
            <a href="https://discord.gg/YyhX6KHE27" class="btn btn-primary">
              <i class="bi bi-discord"></i> Join the Discord server
            </a>
          </p>
        </div>
        <div class="col-md-5 col-lg-12">
          <TopGamesCovers />
        </div>
      </template>
      <template v-else>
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
          <StatsNumbersCard
            title="Your stats"
            :user="authenticatedUser"
            :days="days"
          />
        </div>

        <div class="col-12">
          <!-- one card, the picker applies to everything in it -->
          <div class="card">
            <h2 class="card-header">Your most played</h2>
            <div class="card-body">
              <DateRangerPicker
                storageKey="mostPlayed"
                :relativeMillis="30 * 24 * 60 * 60 * 1000"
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
                    :user="authenticatedUser"
                    :after="topAfter"
                    :before="topBefore"
                    :limit="10"
                  />
                </div>
                <div class="col-lg">
                  <TopPlatformsList
                    :user="authenticatedUser"
                    :after="topAfter"
                    :before="topBefore"
                    :limit="10"
                  />
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="col-12">
          <RecentActivityCard
            title="Your recent activity"
            :user="authenticatedUser"
            :limit="10"
            linkProfile
          />
        </div>
      </template>
    </template>
  </div>
</template>
