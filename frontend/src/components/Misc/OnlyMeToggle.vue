<script setup lang="ts">
import { computed } from "vue";
import { useOnlyMe } from "../../composables/useOnlyMe";

// the navbar's Everyone / Just Me switch: everyone's activity or only the logged in user's.
// one button showing the current one, blue for everyone, green for just me, red when quarantined. explained on hover
const { onlyMe, forcedByPrivate, quarantined } = useOnlyMe();

const color = computed(() => {
  if (quarantined.value) return "btn-danger";
  return onlyMe.value ? "btn-success" : "btn-primary";
});

const title = computed(() => {
  if (quarantined.value) {
    return "Your account is quarantined and separated from all other stats.";
  }
  if (forcedByPrivate.value) {
    return "Stats for just you. Your account is private, so it is left out of everyone's";
  }
  if (onlyMe.value) return "Stats for just you (click for everyone's)";
  return "Stats for everyone (click for just yours)";
});
</script>

<template>
  <!-- the title is on a wrapper, a disabled button doesn't show its own -->
  <span class="d-inline-block" :title="title">
    <button
      class="btn"
      :class="color"
      :disabled="forcedByPrivate"
      :aria-label="title"
      :aria-pressed="onlyMe"
      @click="onlyMe = !onlyMe"
    >
      <i class="bi" :class="onlyMe ? 'bi-person-fill' : 'bi-people-fill'"></i>
    </button>
  </span>
</template>
