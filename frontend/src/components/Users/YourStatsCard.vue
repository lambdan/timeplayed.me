<script setup lang="ts">
import DiscordAvatar from "../DiscordAvatar.vue";
import InfoStatTiles from "../Misc/InfoStatTiles.vue";
import type { GameWithStats, PlatformWithStats, User } from "../../api.models";

// the logged in user's own numbers on a game or platform page, where the rest is about everyone
defineProps<{
  user: User;
  stats: GameWithStats["stats"] | PlatformWithStats["stats"];
  /** see InfoStatTiles */
  counts: { label: string; value: number }[];
  /** what the page is about, to link to their activities for it */
  filter: { game: number } | { platform: number };
}>();
</script>

<template>
  <div class="card border-primary">
    <h2
      class="card-header d-flex align-items-center gap-2 border-primary bg-primary-subtle"
    >
      <DiscordAvatar :user="user" :maxWidth="40" />
      Your stats
    </h2>
    <div class="card-body">
      <InfoStatTiles :stats="stats" :counts="counts" />
    </div>
    <div class="card-footer text-end">
      <RouterLink :to="{ path: `/user/${user.id}/activities`, query: filter }"
        >Your activities</RouterLink
      >
    </div>
  </div>
</template>
