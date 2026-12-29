<script setup lang="ts">
import { computed } from "vue";
import type { GameWithStats, PlatformWithStats } from "../../api.models";
import type { FamilyKind, FamilyRow } from "../../utils.family";
import PlatformBadge from "../Badges/PlatformBadge.vue";
import CroppedCover from "../Games/CroppedCover.vue";
import GameName from "../Games/GameName.vue";
import ExpandToggle from "../Misc/ExpandToggle.vue";

// the name cell of a game or platform in a list: arrow, cover or badge, and link
const props = defineProps<{
  kind: FamilyKind;
  row: FamilyRow;
  /** has an arrow. Without it there's an empty space, so the rows line up */
  expandable?: boolean;
  /** no arrow and no space for it */
  flat?: boolean;
}>();
const expanded = defineModel<boolean>("expanded", { required: true });

const game = computed(() =>
  props.kind === "games" ? (props.row as GameWithStats) : undefined,
);
const platform = computed(() =>
  props.kind === "platforms" ? (props.row as PlatformWithStats) : undefined,
);
</script>

<template>
  <div class="d-flex align-items-center gap-2">
    <template v-if="!flat">
      <ExpandToggle v-if="expandable" v-model="expanded" />
      <!-- same width as the arrow -->
      <span v-else class="flex-shrink-0" style="width: 1em"></span>
    </template>
    <CroppedCover
      v-if="game"
      thumbnail
      :gameId="game.id"
      class="flex-shrink-0"
      :class="{ 'opacity-50': expanded }"
      style="width: 28px"
    />
    <PlatformBadge
      v-if="platform"
      :platform="platform"
      :showName="false"
      class="flex-shrink-0"
      :class="{ 'opacity-50': expanded }"
    />
    <a
      :href="game ? `/game/${row.id}` : `/platform/${row.id}`"
      class="link-underline link-underline-opacity-0 text-break"
      :class="{ 'opacity-50': expanded }"
    >
      <GameName v-if="game" :game="game" />
      <template v-if="platform">{{ platform.display_name }}</template>
    </a>
  </div>
</template>
