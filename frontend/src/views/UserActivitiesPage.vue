<script setup lang="ts">
import ActivityTable from "../components/Lists/ActivityTable.vue";
import UserSubPage from "../components/Users/UserSubPage.vue";
</script>

<template>
  <UserSubPage what="activities" v-slot="{ user }">
    <ActivityTable :user="user" />
  </UserSubPage>
</template>
