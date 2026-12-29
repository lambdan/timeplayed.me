<script setup lang="ts">
import type { User } from "../../api.models";
import { useRecaps } from "../../composables/useRecaps";

defineProps<{ user: User }>();
const { announced, dismissAnnouncement } = useRecaps();
</script>

<template>
  <div v-if="announced">
    <div class="alert alert-success alert-dismissible mb-0">
      <i class="bi bi-calendar-check"></i> {{ announced.year }} recaps are out:
      <a :href="`/user/${user.id}/recap/${announced.year}`" class="alert-link"
        >see yours</a
      >
      <button
        type="button"
        class="btn-close"
        aria-label="Close"
        @click="dismissAnnouncement"
      ></button>
    </div>
  </div>
</template>
