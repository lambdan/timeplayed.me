<script setup lang="ts">
import StatsList from "../components/Lists/StatsList.vue";
import UserSubPage from "../components/Users/UserSubPage.vue";
</script>

<template>
  <UserSubPage what="platforms" v-slot="{ user }">
    <StatsList kind="platforms" :user="user" />
  </UserSubPage>
</template>
