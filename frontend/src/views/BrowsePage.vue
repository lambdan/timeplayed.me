<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import TopGamesList from "../components/Games/TopGamesList.vue";
import TopPlayersCard from "../components/Users/TopPlayersCard.vue";
import TopPlatformsList from "../components/Platforms/TopPlatformsList.vue";
import { useOnlyMe } from "../composables/useOnlyMe";

// games, players and platforms in one place. most played first, a search narrows all three
const route = useRoute();
const router = useRouter();
// the navbar toggle: games and platforms can be only the user's own. players stay, to find people
const { me } = useOnlyMe();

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
  <div class="row g-4">
    <div class="col-12">
      <div class="card">
        <h1 class="card-header">Browse</h1>
        <div class="card-body">
          <input
            v-model="input"
            @input="searchChanged"
            type="search"
            class="form-control form-control-lg"
            placeholder="Search games, players and platforms"
            autofocus
          />
        </div>
      </div>
    </div>

    <div class="col-lg-4">
      <div class="card h-100">
        <div class="card-body">
          <TopGamesList :user="me" :search="search" :limit="10" />
        </div>
        <div class="card-footer text-end">
          <a href="/games">All games</a>
        </div>
      </div>
    </div>
    <div class="col-lg-4">
      <div class="card h-100">
        <div class="card-body">
          <TopPlayersCard :compact="true" :search="search" :limit="10" />
        </div>
        <div class="card-footer text-end">
          <a href="/users">All players</a>
        </div>
      </div>
    </div>
    <div class="col-lg-4">
      <div class="card h-100">
        <div class="card-body">
          <TopPlatformsList :user="me" :search="search" :limit="10" />
        </div>
        <div class="card-footer text-end">
          <a href="/platforms">All platforms</a>
        </div>
      </div>
    </div>
  </div>
</template>
