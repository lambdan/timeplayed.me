<script setup lang="ts">
import { computed, onUnmounted, ref } from "vue";
import { useLiveActivity } from "../composables/useLiveActivity";
import { useLookups } from "../composables/useLookups";
import DurationBadge from "./Badges/DurationBadge.vue";
import PlatformBadge from "./Badges/PlatformBadge.vue";
import CroppedCover from "./Games/CroppedCover.vue";
import GameName from "./Games/GameName.vue";

// what the logged in user is playing right now, so they know it's being tracked.
// under the navbar on every page, only they see it
type Session = {
  source: "manual" | "discord";
  started: number;
  gameId: number | null;
  platformId: number | null;
  /** Discord's names, for games and platforms that aren't here yet */
  gameName?: string;
  platformName?: string;
};

const { liveActivity, discordPlaying } = useLiveActivity();
const lookups = useLookups();

const sessions = computed(() => {
  const all: Session[] = [];
  const manual = liveActivity.value;
  if (manual) {
    all.push({
      source: "manual",
      started: manual.started,
      gameId: manual.game_id,
      platformId: manual.platform_id,
    });
  }
  for (const p of discordPlaying.value) {
    // tracked both ways, it's stored once
    if (manual && p.game_id === manual.game_id) continue;
    all.push({
      source: "discord",
      started: p.started,
      gameId: p.game_id,
      platformId: p.platform_id,
      gameName: p.game_name,
      platformName: p.platform,
    });
  }
  return all;
});

function game(session: Session) {
  return session.gameId === null ? undefined : lookups.game(session.gameId);
}
function platform(session: Session) {
  return session.platformId === null
    ? undefined
    : lookups.platform(session.platformId);
}

// ticks every second, so durations count up
const now = ref(Date.now());
const timer = setInterval(() => (now.value = Date.now()), 1000);
onUnmounted(() => clearInterval(timer));
</script>

<template>
  <!-- z-2: over the page when scrolling, but under the navbar's menus -->
  <div
    v-if="sessions.length"
    class="sticky-top z-2 bg-success-subtle border-bottom border-success-subtle"
  >
    <div class="container">
      <div
        v-for="s in sessions"
        :key="`${s.source}|${s.gameId}|${s.gameName}|${s.platformId}`"
        class="d-flex align-items-center gap-2 py-1"
      >
        <i
          class="bi"
          :class="s.source === 'discord' ? 'bi-discord' : 'bi-stopwatch'"
          :title="
            s.source === 'discord' ? 'Tracked by Discord' : 'Tracked manually'
          "
        ></i>
        <span class="d-none d-md-inline">Playing</span>
        <CroppedCover
          v-if="s.gameId !== null"
          :gameId="s.gameId"
          thumbnail
          class="flex-shrink-0"
          style="width: 24px"
        />
        <!-- until an admin approved it, only Discord's name says what it is -->
        <a
          v-if="game(s) && (game(s)!.approved || !s.gameName)"
          :href="`/game/${s.gameId}`"
          class="link-underline link-underline-opacity-0 text-truncate"
          ><GameName :game="game(s)!"
        /></a>
        <span v-else class="text-truncate">{{ s.gameName }}</span>
        <template v-if="platform(s)">
          <PlatformBadge
            :platform="platform(s)!"
            class="d-none d-md-inline flex-shrink-0"
          />
          <PlatformBadge
            :platform="platform(s)!"
            :showName="false"
            class="d-md-none flex-shrink-0"
          />
        </template>
        <span v-else class="text-body-secondary">{{ s.platformName }}</span>
        <DurationBadge
          class="flex-shrink-0"
          :seconds="Math.max(0, Math.floor((now - s.started) / 1000))"
        />
        <a
          v-if="s.source === 'manual'"
          href="/manual-tracking"
          class="ms-auto flex-shrink-0"
          >Manage</a
        >
      </div>
    </div>
  </div>
</template>
