<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import TopGamesList from "../components/Games/TopGamesList.vue";
import TopPlayersCard from "../components/Users/TopPlayersCard.vue";
import TopPlatformsList from "../components/Platforms/TopPlatformsList.vue";

// games, platforms and players in one place. most played first, a search narrows all three
const route = useRoute();
const router = useRouter();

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
          <TopGamesList :search="search" :limit="10" />
        </div>
        <div class="col-lg-4">
          <div class="d-flex align-items-baseline justify-content-between">
            <h2 class="h4">Platforms</h2>
            <a href="/platforms">All platforms</a>
          </div>
          <TopPlatformsList :search="search" :limit="10" />
        </div>
        <div class="col-lg-4">
          <div class="d-flex align-items-baseline justify-content-between">
            <h2 class="h4">Players</h2>
            <a href="/users">All players</a>
          </div>
          <TopPlayersCard :compact="true" :search="search" :limit="10" />
        </div>
      </div>
    </div>
  </div>
</template>
