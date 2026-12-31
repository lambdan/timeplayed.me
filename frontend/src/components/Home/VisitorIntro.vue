<script setup lang="ts">
import { ref } from "vue";
import type { Totals } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { DISCORD_INVITE_URL } from "../../globals";
import TopList from "../Lists/TopList.vue";
import TopListCard from "../Misc/TopListCard.vue";

// what the site is, next to everyone's most played games as an example of it
const totals = ref<Totals>();
TimeplayedAPI.getTotals({}).then((t) => {
  totals.value = t;
});
</script>

<template>
  <div class="row gx-lg-5 gy-5 align-items-center py-lg-4">
    <div class="col-lg-6">
      <h1 class="display-4 fw-bold">All your hours</h1>
      <p class="lead text-body-secondary mb-4">
        across all your games on any platform (...from now on)
      </p>
      <div class="d-flex gap-3 mb-3">
        <i class="bi bi-discord fs-3 text-primary"></i>
        <div>
          <h2 class="h6 fw-bold mb-0">Automatic</h2>
          <div class="text-body-secondary">
            PC games and <a href="/help#consoles">some consoles</a> are tracked
            through Discord. Join the server with
            <a href="/help#what-is-tracked">activity sharing enabled</a> and
            you're in.
          </div>
        </div>
      </div>
      <div class="d-flex gap-3 mb-3">
        <i class="bi bi-stopwatch fs-3 text-primary"></i>
        <div>
          <h2 class="h6 fw-bold mb-0">Manual</h2>
          <div class="text-body-secondary">
            Everything else can be tracked manually, from any device.
          </div>
        </div>
      </div>
      <div class="d-flex gap-3 mb-4">
        <i class="bi bi-code-slash fs-3 text-primary"></i>
        <div>
          <h2 class="h6 fw-bold mb-0">API</h2>
          <div class="text-body-secondary">
            Build your own tracking with the
            <a href="/help#api-section">API</a>.
          </div>
        </div>
      </div>
      <div class="d-flex flex-wrap gap-2">
        <a :href="DISCORD_INVITE_URL" class="btn btn-primary btn-lg">
          <i class="bi bi-discord"></i> Join the Discord server
        </a>
        <a href="/login" class="btn btn-outline-primary btn-lg">Log in</a>
      </div>
    </div>
    <div class="col-lg-6">
      <TopListCard
        title="Most played games"
        allHref="/games"
        allLabel="All games"
      >
        <TopList kind="games" :limit="8" bars />
        <template #footer>
          <span v-if="totals" class="text-body-secondary">
            {{ Math.round(totals.seconds / 3600).toLocaleString("en") }} hours,
            {{ totals.game_count.toLocaleString("en") }} games
          </span>
        </template>
      </TopListCard>
    </div>
  </div>
</template>
