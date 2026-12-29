<script setup lang="ts">
import type { Game } from "../../api.models";

// the game's own and external IDs, as a muted line
defineProps<{ game: Game }>();
</script>

<template>
  <div>
    ID {{ game.id }}
    <template v-if="game.igdb_id">
      · IGDB
      <a v-if="game.igdb_url" :href="game.igdb_url" class="link-secondary">{{
        game.igdb_id
      }}</a>
      <template v-else>{{ game.igdb_id }}</template>
    </template>
    <template v-if="game.steam_id">
      · Steam
      <a
        :href="'https://store.steampowered.com/app/' + game.steam_id"
        class="link-secondary"
        >{{ game.steam_id }}</a
      >
    </template>
  </div>
</template>
