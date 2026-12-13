<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { TimeplayedAPI } from "../../api.client";
import type { Game, GameCover } from "../../api.models";
import { useNsfw } from "../../composables/useNsfw";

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
const game = ref<Game>();
const cover = ref<GameCover>();
const { isCensored } = useNsfw();
// NSFW covers stay on the preview (a few pixels), blurred
const blurred = computed(() => isCensored(game.value));

const imageUrl = computed(() => {
  if (!cover.value) return undefined;
  const version = blurred.value
    ? "preview"
    : props.thumbnail
      ? "thumbnail"
      : "display";
  return cover.value.versions[version]?.url ?? NO_COVER;
});

// only IGDB's are credited, uploaded covers can be from anywhere
const credits = computed(() => {
  if (!props.showCredits || blurred.value) return undefined;
  if (cover.value?.source !== "IGDB") return undefined;
  return cover.value.credits ?? undefined;
});

const imgStyle = computed(() => {
  const style = {
    maxHeight: props.maxHeight ? props.maxHeight + "px" : undefined,
    maxWidth: props.maxWidth ? props.maxWidth + "px" : undefined,
  };
  if (!blurred.value || imageUrl.value === NO_COVER) return style;
  return {
    ...style,
    // the preview is tiny, stretch it to the size the cover would have
    height: props.maxHeight ? props.maxHeight + "px" : undefined,
    width: props.maxWidth ? props.maxWidth + "px" : undefined,
    filter: "blur(12px)",
    // scaled up a bit, so the blurry edges are cut off by the overflow-hidden wrapper
    transform: "scale(1.15)",
  };
});

async function load() {
  [game.value, cover.value] = await Promise.all([
    TimeplayedAPI.getGame(props.gameId),
    TimeplayedAPI.getGameCover(props.gameId),
  ]).catch(() => [undefined, undefined]);
}

onMounted(load);
watch(() => props.gameId, load);
</script>

<template>
  <div style="display: inline-block">
    <div
      v-if="imageUrl"
      :class="{ 'overflow-hidden': blurred }"
      style="display: inline-block; position: relative"
    >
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
