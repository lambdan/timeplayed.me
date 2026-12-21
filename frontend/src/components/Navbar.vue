<script setup lang="ts">
import { computed } from "vue";
import { useRoute } from "vue-router";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import { useLiveActivity } from "../composables/useLiveActivity";
import DiscordAvatar from "./DiscordAvatar.vue";
import OnlyMeToggle from "./Misc/OnlyMeToggle.vue";

const { authenticatedUser, isAdmin, logoutSession } = useAuthenticatedUser();
// only on the pages that follow it (meta.onlyMe in the router)
const route = useRoute();
const showOnlyMe = computed(
  () => !!authenticatedUser.value && !!route.meta.onlyMe,
);
// highlighted while a manual tracking session is running, so it isn't forgotten
const { liveActivity } = useLiveActivity();
</script>

<template>
  <nav class="navbar navbar-expand-lg bg-body-tertiary">
    <div class="container">
      <a href="/" class="navbar-brand">timeplayed.me</a>
      <!-- in the bar on phones, so it doesn't hide in the collapsed menu -->
      <OnlyMeToggle v-if="showOnlyMe" class="d-lg-none ms-auto me-2" />
      <!-- green while a manual tracking session is running, like the button in the menu -->
      <button
        class="navbar-toggler"
        :class="{ 'bg-success border-success': liveActivity }"
        type="button"
        data-bs-toggle="collapse"
        data-bs-target="#navbarSupportedContent"
        aria-controls="navbarSupportedContent"
        aria-expanded="false"
        aria-label="Toggle navigation"
      >
        <span class="navbar-toggler-icon"></span>
      </button>

      <div class="collapse navbar-collapse" id="navbarSupportedContent">
        <ul class="navbar-nav gap-1">
          <li class="nav-item">
            <a class="nav-link" href="/">
              <i class="bi bi-house-fill"></i> Home</a
            >
          </li>
          <!-- users, games and platforms are reached through browse -->
          <li class="nav-item">
            <a class="nav-link" href="/browse"
              ><i class="bi bi-search"></i> Browse</a
            >
          </li>
          <li class="nav-item">
            <a class="nav-link" href="/stats"
              ><i class="bi bi-bar-chart-fill"></i> Stats</a
            >
          </li>
          <li class="nav-item">
            <a
              :class="liveActivity ? 'btn btn-success' : 'nav-link'"
              href="/manual-tracking"
              ><i class="bi bi-stopwatch"></i> Manual Tracking</a
            >
          </li>

          <li class="nav-item">
            <a class="nav-link" href="/help"
              ><i class="bi bi-question-circle"></i> Help</a
            >
          </li>

          <li v-if="isAdmin" class="nav-item">
            <a class="btn btn-outline-warning" href="/admin"
              ><i class="bi bi-shield-fill-exclamation"></i> Admin</a
            >
          </li>

          <li v-if="!authenticatedUser" class="nav-item">
            <a class="nav-link" href="/login"
              ><i class="bi bi-shield-lock"></i> Log in</a
            >
          </li>
        </ul>

        <!-- on phones it's in the bar instead, next to the menu button -->
        <OnlyMeToggle v-if="showOnlyMe" class="d-none d-lg-flex ms-auto me-2" />

        <!-- a navbar-nav dropdown: on phones the menu opens inline in the collapsed navbar -->
        <!-- pushed right, unless the toggle already is -->
        <ul
          v-if="authenticatedUser"
          class="navbar-nav"
          :class="{ 'ms-lg-auto': !showOnlyMe }"
        >
          <li class="nav-item dropdown">
            <button
              class="nav-link d-flex align-items-center gap-2 rounded-pill py-lg-0"
              type="button"
              data-bs-toggle="dropdown"
              aria-expanded="false"
              :aria-label="authenticatedUser.display_name"
            >
              <DiscordAvatar
                :user="authenticatedUser"
                :link="false"
                :maxWidth="36"
                :classes="['rounded-circle']"
              />
              <!-- in the collapsed menu on phones the avatar alone would look lost -->
              <span class="d-lg-none">{{
                authenticatedUser.display_name
              }}</span>
            </button>
            <ul class="dropdown-menu dropdown-menu-lg-end">
              <li>
                <a
                  class="dropdown-item"
                  :href="'/user/' + authenticatedUser.id"
                >
                  <i class="bi bi-person"></i>
                  {{ authenticatedUser.display_name }}
                </a>
              </li>
              <li>
                <a class="dropdown-item" href="/settings">
                  <i class="bi bi-gear"></i> Settings
                </a>
              </li>
              <li>
                <a class="dropdown-item" href="https://discord.gg/YyhX6KHE27">
                  <i class="bi bi-discord"></i> Discord server
                </a>
              </li>
              <li><hr class="dropdown-divider" /></li>
              <li>
                <button
                  class="dropdown-item text-danger"
                  @click="logoutSession"
                >
                  <i class="bi bi-box-arrow-right"></i> Logout
                </button>
              </li>
            </ul>
          </li>
        </ul>
      </div>
    </div>
  </nav>
</template>
