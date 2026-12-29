<script setup lang="ts">
import RecentlyPlayedCovers from "../components/Games/RecentlyPlayedCovers.vue";
import AdminReviewBanner from "../components/Admin/AdminReviewBanner.vue";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import { useRecaps } from "../composables/useRecaps";

const { announced, dismissAnnouncement } = useRecaps();
const { authenticatedUser, isAdmin, loadingAuthenticatedUser } =
  useAuthenticatedUser();
</script>

<template>
  <div class="row g-4">
    <AdminReviewBanner v-if="isAdmin" class="col-12" />

    <!-- waits for the logged in user, so the page doesn't move when their banner shows up -->
    <template v-if="!loadingAuthenticatedUser">
      <template v-if="authenticatedUser">
        <div class="col-12">
          <div class="alert alert-primary mb-0">
            <i class="bi bi-person-check"></i> Logged in as
            {{ authenticatedUser.name }}:
            <a :href="`/user/${authenticatedUser.id}`" class="alert-link"
              >see your profile</a
            >
          </div>
        </div>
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
      </template>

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
          To get started, join the Discord server. If you have Discord activity
          sharing enabled, your playtime will automatically start showing up
          here (<a href="/help#what-is-tracked">more info</a>).
        </p>
        <p>
          <a href="https://discord.gg/YyhX6KHE27" class="btn btn-primary">
            <i class="bi bi-discord"></i> Join the Discord server
          </a>
        </p>
      </div>
      <div class="col-md-5 col-lg-12">
        <RecentlyPlayedCovers />
      </div>
    </template>
  </div>
</template>
