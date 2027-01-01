<script setup lang="ts">
import { onMounted, ref } from "vue";
import { TimeplayedAPI } from "../../api.client";
import type { Recap } from "../../api.models";
import { isNewRecap, useRecaps } from "../../composables/useRecaps";

// links to the user's recaps, for the years they played in
const props = defineProps<{ userId: number }>();

// newest first
const recaps = ref<Recap[]>([]);
const { load } = useRecaps();

onMounted(async () => {
  const candidates = await load();
  // a session belongs to the year it ended in (local time), same as the recap
  const totals = await Promise.all(
    candidates.map(({ year }) =>
      TimeplayedAPI.getTotals({
        users: String(props.userId),
        after: new Date(year, 0, 1).getTime(),
        before: new Date(year + 1, 0, 1).getTime(),
      }),
    ),
  );
  recaps.value = candidates.filter((_, i) => totals[i].activity_count > 0);
});
</script>

<template>
  <div v-if="recaps.length > 0" class="small text-muted">
    {{ recaps.length === 1 ? "Recap" : "Recaps" }}:
    <template v-for="(recap, i) in recaps" :key="recap.year">
      <a :href="`/user/${userId}/recap/${recap.year}`">{{ recap.year }}</a>
      <span v-if="isNewRecap(recap)" class="badge text-bg-success ms-1"
        >New</span
      ><template v-if="i < recaps.length - 1">, </template>
    </template>
  </div>
</template>
