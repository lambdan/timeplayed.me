<script setup lang="ts">
import DiscordAvatar from "../DiscordAvatar.vue";
import InfoStatTiles from "../Misc/InfoStatTiles.vue";
import PlaytimeHeatmap from "../Charts/PlaytimeHeatmap.vue";
import type {
  Game,
  GameWithStats,
  Platform,
  PlatformWithStats,
  User,
} from "../../api.models";

// the logged in user's own numbers on a game or platform page, where the rest is about everyone
defineProps<{
  user: User;
  stats: GameWithStats["stats"] | PlatformWithStats["stats"];
  /** see InfoStatTiles */
  counts: { label: string; value: number }[];
  /** what the page is about, one of them */
  game?: Game;
  platform?: Platform;
  /** with game: also its child games */
  includeChildren?: boolean;
  /** with platform: also its child platforms */
  includeChildPlatforms?: boolean;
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
      <PlaytimeHeatmap
        class="mt-3"
        :user="user"
        :game="game"
        :includeChildren="includeChildren"
        :platform="platform"
        :includeChildPlatforms="includeChildPlatforms"
      />
    </div>
    <div class="card-footer text-end">
      <RouterLink
        :to="{
          path: `/user/${user.id}/activities`,
          query: { game: game?.id, platform: platform?.id },
        }"
        >Your activities</RouterLink
      >
    </div>
  </div>
</template>
