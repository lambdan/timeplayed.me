<script setup lang="ts">
import { onMounted, ref } from "vue";
import { TimeplayedAPI } from "../../api.client";
import { useRecaps } from "../../composables/useRecaps";

// links to the user's recaps, for the years they played in
const props = defineProps<{ userId: number }>();

// newest first
const years = ref<number[]>([]);
const { load } = useRecaps();

onMounted(async () => {
  const candidates = (await load()).map((r) => r.year);
  // a session belongs to the year it ended in (local time), same as the recap
  const totals = await Promise.all(
    candidates.map((year) =>
      TimeplayedAPI.getTotals({
        users: String(props.userId),
        after: new Date(year, 0, 1).getTime(),
        before: new Date(year + 1, 0, 1).getTime(),
      }),
    ),
  );
  years.value = candidates.filter((_, i) => totals[i].activity_count > 0);
});
</script>

<template>
  <div v-if="years.length > 0" class="small text-muted">
    {{ years.length === 1 ? "Recap" : "Recaps" }}:
    <template v-for="(year, i) in years" :key="year">
      <a :href="`/user/${userId}/recap/${year}`">{{ year }}</a><template
        v-if="i < years.length - 1"
        >,
      </template>
    </template>
  </div>
</template>
