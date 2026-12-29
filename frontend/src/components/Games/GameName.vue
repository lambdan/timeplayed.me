<script setup lang="ts">
defineProps<{ game: { name: string; nsfw?: boolean } }>();
</script>

<template>
  <span
    >{{ game.name
    }}<i
      v-if="game.nsfw"
      class="bi bi-incognito text-warning ms-1"
      title="NSFW, only you can see this"
    ></i
  ></span>
</template>
