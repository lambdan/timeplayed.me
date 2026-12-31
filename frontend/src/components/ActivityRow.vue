<script setup lang="ts">
import type { Activity } from "../api.models";
import { useLookups } from "../composables/useLookups";
import DurationBadge from "./Badges/DurationBadge.vue";
import CroppedCover from "./Games/CroppedCover.vue";
import GameName from "./Games/GameName.vue";
import PlatformBadge from "./Badges/PlatformBadge.vue";

// one of a user's activities, in a list. the last cell (when it happened) is up to the list, as a slot
const props = defineProps<{
  /** one that's still being played has no id yet */
  activity: Pick<Activity, "seconds"> & {
    game_id: number | null;
    /** Discord's name, for a game that isn't here yet */
    game_name?: string | null;
    platform_id: number | null;
    id?: number;
    hidden?: boolean;
  };
  /** duration to show, if not the whole activity (like the part played on one day) */
  seconds?: number;
}>();

const lookups = useLookups();
const shown = () => props.seconds ?? props.activity.seconds;
</script>

<template>
  <tr>
    <!-- on phones there's only room for one of the cover and the name -->
    <td class="d-none d-md-table-cell" style="width: 50px">
      <CroppedCover
        v-if="activity.game_id !== null"
        :gameId="activity.game_id"
        thumbnail
        style="width: 32px"
      />
    </td>
    <td class="w-100 text-break">
      <span v-if="activity.game_id === null">{{ activity.game_name }}</span>
      <!-- a hidden game has no page -->
      <span v-else-if="activity.hidden" class="text-body-secondary"
        ><GameName
          v-if="lookups.game(activity.game_id)"
          :game="lookups.game(activity.game_id)!"
      /></span>
      <a
        v-else
        :href="`/game/${activity.game_id}`"
        class="link-underline link-underline-opacity-0"
        ><GameName
          v-if="lookups.game(activity.game_id)"
          :game="lookups.game(activity.game_id)!"
      /></a>
    </td>
    <!-- width 1% = only as wide as the content, so these stay together at the end -->
    <td class="d-none d-md-table-cell" style="width: 1%">
      <PlatformBadge
        v-if="activity.platform_id && lookups.platform(activity.platform_id)"
        :platform="lookups.platform(activity.platform_id)!"
        :showName="false"
      />
    </td>
    <td class="text-nowrap px-md-3" style="width: 1%">
      <DurationBadge
        :seconds="shown()"
        :href="activity.id ? `/activity/${activity.id}` : undefined"
        :title="`${activity.seconds} seconds`"
      />
      <!-- only its user sees it -->
      <i
        v-if="activity.hidden"
        class="bi bi-eye-slash text-warning ms-1"
        title="This activity is hidden and not included in stats"
      ></i>
    </td>
    <td class="text-nowrap" style="width: 1%">
      <slot />
    </td>
  </tr>
</template>
