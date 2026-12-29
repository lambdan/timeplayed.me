<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import RecentGamesList from "../components/Lists/RecentGamesList.vue";
import TopList from "../components/Lists/TopList.vue";
import TrendingList from "../components/Lists/TrendingList.vue";
import TopPlayersList from "../components/Users/TopPlayersList.vue";

// games, platforms and players in one place. most played first, a search narrows all three
const route = useRoute();
const router = useRouter();

const TRENDING_DAYS = 30;

const input = ref((route.query.q as string) ?? "");
const search = ref(input.value.trim());

let timeout: ReturnType<typeof setTimeout>;
function searchChanged() {
  clearTimeout(timeout);
  timeout = setTimeout(() => {
    search.value = input.value.trim();
    // in the url, so a search can be linked
    router.replace({ query: search.value ? { q: search.value } : {} });
  }, 300);
}
</script>

<template>
  <div class="card">
    <h1 class="card-header">Browse</h1>
    <div class="card-body">
      <input
        v-model="input"
        @input="searchChanged"
        type="search"
        class="form-control form-control-lg mb-4"
        placeholder="Search games, platforms and players"
        autofocus
      />
      <div class="row g-4">
        <div class="col-lg-4">
          <div class="d-flex align-items-baseline justify-content-between">
            <h2 class="h4">Games</h2>
            <a href="/games">All games</a>
          </div>
          <TopList kind="games" :search="search" :limit="10" />
        </div>
        <div class="col-lg-4">
          <div class="d-flex align-items-baseline justify-content-between">
            <h2 class="h4">Platforms</h2>
            <a href="/platforms">All platforms</a>
          </div>
          <TopList kind="platforms" :search="search" :limit="10" />
        </div>
        <div class="col-lg-4">
          <div class="d-flex align-items-baseline justify-content-between">
            <h2 class="h4">Players</h2>
            <a href="/users">All players</a>
          </div>
          <TopPlayersList :search="search" :limit="10" />
        </div>
      </div>
    </div>
  </div>

  <!-- not affected by the search, so only without one -->
  <div v-if="!search" class="row g-4 mt-0">
    <div class="col-lg-6">
      <div class="card h-100">
        <div
          class="card-header d-flex align-items-baseline justify-content-between"
        >
          <h2 class="mb-0">Trending</h2>
          <span class="text-body-secondary"
            >Players, last {{ TRENDING_DAYS }} days</span
          >
        </div>
        <div class="card-body">
          <TrendingList :days="TRENDING_DAYS" :limit="10" />
        </div>
      </div>
    </div>
    <div class="col-lg-6">
      <div class="card h-100">
        <div class="card-header">
          <h2 class="mb-0">Recently played</h2>
        </div>
        <div class="card-body">
          <RecentGamesList :limit="10" />
        </div>
      </div>
    </div>
  </div>
</template>
