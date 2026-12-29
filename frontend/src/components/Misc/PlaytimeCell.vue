<script setup lang="ts">
import { computed } from "vue";
import { formatDuration } from "../../utils";

// table cell with a playtime, on a bar when there's something to compare it to
const props = defineProps<{
  seconds: number;
  /** the most played in the same list, for the bar */
  mostSeconds?: number;
  /** for rows that are expanded */
  faded?: boolean;
}>();

/** "1.8 hours" as ["1.8", "h"] */
function valueAndUnit(seconds: number): [string, string] {
  const [value, unit] = formatDuration(seconds).split(" ");
  return [value, unit[0]];
}

const label = computed(() => {
  const [value, unit] = valueAndUnit(props.seconds);
  // with bars the unit is only on the top row, and on rows with another one (minutes
  // below hours)
  const isTop = props.seconds === props.mostSeconds;
  if (props.mostSeconds && !isTop) {
    const [, topUnit] = valueAndUnit(props.mostSeconds);
    if (unit === topUnit) return value;
  }
  return `${value} ${unit}`;
});
</script>

<template>
  <td v-if="mostSeconds" style="width: 33%">
    <div
      class="position-relative text-nowrap px-2 py-1"
      :class="{ 'opacity-50': faded }"
    >
      <div
        class="position-absolute top-0 start-0 h-100 rounded bg-primary opacity-50"
        :style="{ width: `${(seconds / mostSeconds) * 100}%` }"
      ></div>
      <span class="position-relative">{{ label }}</span>
    </div>
  </td>
  <td v-else class="text-end text-nowrap">
    <span :class="{ 'opacity-50': faded }">{{ label }}</span>
  </td>
</template>
