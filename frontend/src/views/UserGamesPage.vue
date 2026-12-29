<script setup lang="ts">
import StatsList from "../components/Lists/StatsList.vue";
import UserSubPage from "../components/Users/UserSubPage.vue";
</script>

<template>
  <UserSubPage what="games" v-slot="{ user }">
    <StatsList kind="games" :user="user" />
  </UserSubPage>
</template>
