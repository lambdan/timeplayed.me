<script setup lang="ts">
import { ref } from "vue";
import DateRangerPicker from "./DateRangerPicker.vue";

// card around a top list (games, platforms or players), which goes in the slot
const props = defineProps<{
  title: string;
  /** adds a date picker, its range is passed to the slot. All time without it */
  datePicker?: boolean;
  /** link to the full list */
  allHref?: string;
  allLabel?: string;
}>();

const after = ref<Date>();
const before = ref<Date>();
// the list waits for the picker's first range
const ready = ref(!props.datePicker);
</script>

<template>
  <div class="card h-100">
    <div
      class="card-header d-flex flex-wrap align-items-center justify-content-between gap-2"
    >
      <h2 class="mb-0">{{ title }}</h2>
      <DateRangerPicker
        v-if="datePicker"
        :storageKey="title"
        :relativeMillis="-1"
        @updated:both="
          (range) => {
            before = range.before;
            after = range.after;
            ready = true;
          }
        "
      />
    </div>
    <div class="card-body">
      <slot v-if="ready" :after="after" :before="before"></slot>
    </div>
    <div v-if="allHref" class="card-footer d-flex gap-2">
      <slot name="footer"></slot>
      <a :href="allHref" class="ms-auto">{{ allLabel }}</a>
    </div>
  </div>
</template>
