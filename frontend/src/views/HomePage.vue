<script setup lang="ts">
import { ref } from "vue";
import RecentActivityCard from "../components/RecentActivityCard.vue";
import TopGamesList from "../components/Games/TopGamesList.vue";
import TopPlatformsList from "../components/Platforms/TopPlatformsList.vue";
import AdminReviewBanner from "../components/Admin/AdminReviewBanner.vue";
import DateRangerPicker from "../components/Misc/DateRangerPicker.vue";
import TopPlayersCard from "../components/Users/TopPlayersCard.vue";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import { useRecaps } from "../composables/useRecaps";
import { useOnlyMe } from "../composables/useOnlyMe";

const { announced, dismissAnnouncement } = useRecaps();
const { authenticatedUser, isAdmin, loadingAuthenticatedUser } =
  useAuthenticatedUser();
const { me } = useOnlyMe();
// date range for the top lists next to the activity card, set by their picker
const topAfter = ref<Date>();
const topBefore = ref<Date>();
// lists wait for the pickers first range, otherwise they'd fetch all time first
const topReady = ref(false);
</script>

<template>
  <div class="row g-4">
    <AdminReviewBanner v-if="isAdmin" class="col-12" />

    <!-- waits for the logged in user, so it doesn't flash the logged out text -->
    <div
      v-if="!loadingAuthenticatedUser && (!authenticatedUser || announced)"
      class="col-12"
    >
      <!-- logged in users know what the site is, the Discord link is in their navbar menu -->
      <template v-if="!authenticatedUser">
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
          To get started, join the Discord server. If you have Discord activity
          sharing enabled, your playtime will automatically start showing up
          here (<a href="/help#what-is-tracked">more info</a>).
        </p>
        <p>
          <a href="https://discord.gg/YyhX6KHE27" class="btn btn-primary">
            <i class="bi bi-discord"></i> Join the Discord server
          </a>
        </p>
      </template>
      <div v-if="announced" class="alert alert-success alert-dismissible mb-0">
        <template v-if="authenticatedUser">
          <i class="bi bi-calendar-check"></i> {{ announced.year }} recaps are
          out:
          <a
            :href="`/user/${authenticatedUser.id}/recap/${announced.year}`"
            class="alert-link"
            >see yours</a
          >
        </template>
        <template v-else>
          <i class="bi bi-calendar-check"></i> {{ announced.year }} recaps are
          out. <a href="/login" class="alert-link">Log in</a> or visit your
          profile to see yours
        </template>
        <button
          type="button"
          class="btn-close"
          aria-label="Close"
          @click="dismissAnnouncement"
        ></button>
      </div>
    </div>

    <!-- who's playing now and recent activity, and what's been played the most lately next to it.
         waits for the logged in user, it may only want their own (the navbar toggle) -->
    <div v-if="!loadingAuthenticatedUser" class="col-lg-8">
      <RecentActivityCard :key="me?.id" :user="me" :limit="25" showPlaying />
    </div>
    <div v-if="!loadingAuthenticatedUser" class="col-lg-4">
      <!-- one card, the picker applies to everything in it -->
      <div class="card">
        <h2 class="card-header">Most played</h2>
        <div class="card-body d-flex flex-column gap-4">
          <DateRangerPicker
            storageKey="top"
            :relativeMillis="7 * 24 * 60 * 60 * 1000"
            @updated:both="
              ({ before, after }) => {
                topBefore = before;
                topAfter = after;
                topReady = true;
              }
            "
          />
          <template v-if="topReady">
            <TopGamesList
              :user="me"
              :after="topAfter"
              :before="topBefore"
              :limit="10"
            />
            <TopPlatformsList
              :user="me"
              :after="topAfter"
              :before="topBefore"
              :limit="10"
            />
            <TopPlayersCard
              v-if="!me"
              :compact="true"
              :after="topAfter"
              :before="topBefore"
              :limit="10"
            />
          </template>
        </div>
      </div>
    </div>
  </div>
</template>
