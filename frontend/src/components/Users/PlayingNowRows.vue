<script setup lang="ts">
import { onUnmounted, ref } from "vue";
import type { UserPlaying } from "../../api.models";
import ActivityRow from "../ActivityRow.vue";

// what a user is playing right now, as the first rows of their activity list
defineProps<{ playing: UserPlaying[] }>();

// ticks every second, so durations count up
const now = ref(Date.now());
const clock = setInterval(() => (now.value = Date.now()), 1000);
onUnmounted(() => clearInterval(clock));
</script>

<template>
  <ActivityRow
    v-for="p in playing"
    :key="p.game_id ?? p.game_name!"
    :activity="{
      ...p,
      seconds: Math.max(0, Math.floor((now - p.started) / 1000)),
    }"
    style="--bs-table-bg: var(--bs-success-bg-subtle)"
  >
    <span class="d-none d-md-inline">playing now</span>
    <span class="d-md-none">now</span>
  </ActivityRow>
</template>
