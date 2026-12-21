<script setup lang="ts">
import { useOnlyMe } from "../../composables/useOnlyMe";

// the navbar's Everyone | Just Me switch: everyone's activity or only the logged in user's.
// icons, explained on hover. blue for everyone, green for just me
const { onlyMe, forcedByPrivate } = useOnlyMe();
// either half switches it, so it's one big target
function toggle() {
  onlyMe.value = !onlyMe.value;
}
</script>

<template>
  <!-- the private explanation is on the group, disabled buttons don't show their own -->
  <div
    class="btn-group"
    :title="
      forcedByPrivate
        ? 'Your account is private, so it is left out of Everyone'
        : undefined
    "
  >
    <button
      class="btn"
      :class="onlyMe ? 'btn-outline-secondary' : 'btn-primary'"
      :disabled="forcedByPrivate"
      title="Stats for everyone"
      aria-label="Stats for everyone"
      :aria-pressed="!onlyMe"
      @click="toggle"
    >
      <i class="bi bi-people-fill"></i>
    </button>
    <button
      class="btn"
      :class="onlyMe ? 'btn-success' : 'btn-outline-secondary'"
      :disabled="forcedByPrivate"
      title="Stats for just me"
      aria-label="Stats for just me"
      :aria-pressed="onlyMe"
      @click="toggle"
    >
      <i class="bi bi-person-fill"></i>
    </button>
  </div>
</template>
