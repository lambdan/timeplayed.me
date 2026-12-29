<script setup lang="ts">
import { computed, ref, watch } from "vue";
import DiscordAvatar from "../DiscordAvatar.vue";
import PlaytimeCell from "../Misc/PlaytimeCell.vue";
import type { Game, Platform, UserWithStats } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";

// compact ranked list of the players with the most playtime in a date range, like TopGamesList
const props = withDefaults(
  defineProps<{
    game?: Game;
    /** with game: also its child games */
    includeChildren?: boolean;
    platform?: Platform;
    /** with platform: also its child platforms */
    includeChildPlatforms?: boolean;
    /** only users with names matching this */
    search?: string;
    after?: Date;
    before?: Date;
    limit?: number;
    /** playtime on bars, for when there's room */
    bars?: boolean;
  }>(),
  { limit: 10 },
);

const users = ref<UserWithStats[]>([]);
const loading = ref(true);
let latest = 0;
// what the bars are compared to
const mostSeconds = computed(() =>
  props.bars ? users.value[0]?.stats.seconds : undefined,
);

const query = computed(() => ({
  game: props.game?.id,
  include_children: props.includeChildren,
  platform: props.platform?.id,
  include_child_platforms: props.includeChildPlatforms,
  search: props.search || undefined,
  after: props.after?.getTime(),
  before: props.before?.getTime(),
  limit: props.limit,
}));

watch(
  query,
  async () => {
    const request = ++latest;
    loading.value = true;
    const data = await TimeplayedAPI.getUsersStats({
      ...query.value,
      sort: "playtime",
      order: "desc",
    });
    if (request !== latest) return; // changed again meanwhile
    // users without playtime in the range still come back
    users.value = data.filter((u) => u.stats.seconds > 0);
    loading.value = false;
  },
  { immediate: true },
);
</script>

<template>
  <div>
    <div v-if="loading" class="text-center">
      <div class="spinner-border spinner-border-sm" role="status"></div>
    </div>
    <p v-else-if="!users.length" class="text-body-secondary text-center mb-0">
      {{ search ? "No matches" : "Nothing played" }}
    </p>
    <table v-else class="table table-sm table-hover align-middle mb-0">
      <tbody>
        <tr v-for="(user, i) in users" :key="user.id">
          <td class="text-body-secondary" style="width: 1%">{{ i + 1 }}</td>
          <!-- same height as the rows of the other top lists -->
          <td style="width: 50px; height: 50px">
            <DiscordAvatar :user="user" :maxWidth="40" />
          </td>
          <td class="text-break">
            <a
              :href="`/user/${user.id}`"
              class="link-underline link-underline-opacity-0"
              >{{ user.name }}</a
            >
          </td>
          <PlaytimeCell
            :seconds="user.stats.seconds"
            :mostSeconds="mostSeconds"
          />
        </tr>
      </tbody>
    </table>
  </div>
</template>
