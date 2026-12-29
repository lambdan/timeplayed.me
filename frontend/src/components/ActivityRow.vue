<script setup lang="ts">
import type { Activity } from "../api.models";
import { useLookups } from "../composables/useLookups";
import DurationBadge from "./Badges/DurationBadge.vue";
import CroppedCover from "./Games/CroppedCover.vue";
import GameName from "./Games/GameName.vue";
import PlatformBadge from "./Badges/PlatformBadge.vue";

// one of a user's activities, in a list. the last cell (when it happened) is up to the list, as a slot
const props = defineProps<{
  activity: Activity;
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
      <CroppedCover :gameId="activity.game_id" thumbnail style="width: 32px" />
    </td>
    <td class="w-100 text-break">
      <!-- a hidden game has no page -->
      <span v-if="activity.hidden" class="text-body-secondary"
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
        v-if="lookups.platform(activity.platform_id)"
        :platform="lookups.platform(activity.platform_id)!"
        :showName="false"
      />
    </td>
    <td class="text-nowrap px-md-3" style="width: 1%">
      <DurationBadge
        :seconds="shown()"
        :href="`/activity/${activity.id}`"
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
