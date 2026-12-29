<script setup lang="ts">
import { ref } from "vue";
import type { Totals, User } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { formatDuration } from "../../utils";
import DiscordAvatar from "../DiscordAvatar.vue";
import TopList from "../Lists/TopList.vue";
import RecapStatTile from "../Recap/RecapStatTile.vue";

// the logged in user's last 7 days, compared to the 7 days before them
const props = defineProps<{ user: User }>();

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;
const weekAgo = new Date(Date.now() - WEEK_MS);

const week = ref<Totals>();
const weekBefore = ref<Totals>();

async function load() {
  const users = String(props.user.id);
  [week.value, weekBefore.value] = await Promise.all([
    TimeplayedAPI.getTotals({ users, after: weekAgo.getTime() }),
    TimeplayedAPI.getTotals({
      users,
      after: weekAgo.getTime() - WEEK_MS,
      before: weekAgo.getTime(),
    }),
  ]);
}
load();
</script>

<template>
  <div class="card border-primary h-100">
    <h2
      class="card-header d-flex align-items-center gap-2 border-primary bg-primary-subtle"
    >
      <DiscordAvatar :user="user" :maxWidth="36" />
      Your last 7 days
    </h2>
    <div class="card-body">
      <div v-if="!week || !weekBefore" class="text-center">
        <div class="spinner-border spinner-border-sm" role="status"></div>
      </div>
      <div v-else class="row row-cols-2 g-2">
        <div class="col">
          <RecapStatTile
            label="Playtime"
            :value="formatDuration(week.seconds)"
            :sub="`${formatDuration(weekBefore.seconds)} the week before`"
            small
          />
        </div>
        <div class="col">
          <RecapStatTile
            label="Activities"
            :value="`${week.activity_count}`"
            :sub="`${weekBefore.activity_count} the week before`"
            small
          />
        </div>
        <div class="col">
          <RecapStatTile
            label="Games"
            :value="`${week.game_count}`"
            :sub="`${weekBefore.game_count} the week before`"
            small
          />
        </div>
        <div class="col">
          <RecapStatTile
            label="Platforms"
            :value="`${week.platform_count}`"
            :sub="`${weekBefore.platform_count} the week before`"
            small
          />
        </div>
      </div>
      <TopList
        class="mt-3"
        kind="games"
        :user="user"
        :after="weekAgo"
        :limit="5"
        bars
      />
    </div>
    <div class="card-footer text-end">
      <a :href="`/user/${user.id}`">Your profile</a>
    </div>
  </div>
</template>
