<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { TimeplayedAPI } from "../../api.client";
import type { GameCover } from "../../api.models";

const props = withDefaults(
  defineProps<{
    gameId: number;
    clickable?: boolean;
    maxHeight?: number;
    maxWidth?: number;
    /** shown small (like in lists), so a smaller version of the cover is enough */
    thumbnail?: boolean;
    /** where the cover is from, under it */
    showCredits?: boolean;
  }>(),
  {
    clickable: true,
    maxWidth: 0,
    maxHeight: 400,
  },
);

const NO_COVER = `https://placehold.co/600x900?text=No+cover+art`;
const cover = ref<GameCover>();

const imageUrl = computed(() => {
  if (!cover.value) return undefined;
  const version = props.thumbnail ? "thumbnail" : "display";
  return cover.value.versions[version]?.url ?? NO_COVER;
});

// only IGDB's are credited, uploaded covers can be from anywhere
const credits = computed(() => {
  if (!props.showCredits) return undefined;
  if (cover.value?.source !== "IGDB") return undefined;
  return cover.value.credits ?? undefined;
});

const imgStyle = computed(() => ({
  maxHeight: props.maxHeight ? props.maxHeight + "px" : undefined,
  maxWidth: props.maxWidth ? props.maxWidth + "px" : undefined,
}));

async function load() {
  cover.value = await TimeplayedAPI.getGameCover(props.gameId).catch(
    () => undefined,
  );
}

onMounted(load);
watch(() => props.gameId, load);
</script>

<template>
  <div style="display: inline-block">
    <div v-if="imageUrl" style="display: inline-block; position: relative">
      <component
        :is="clickable ? 'a' : 'div'"
        :href="clickable ? `/game/${gameId}` : undefined"
      >
        <img :src="imageUrl" class="img-fluid" :style="imgStyle" />
      </component>
    </div>
    <div v-if="credits" class="small text-body-secondary" :title="credits">
      Cover from IGDB
    </div>
  </div>
</template>
