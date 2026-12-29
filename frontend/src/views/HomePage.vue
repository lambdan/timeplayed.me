<script setup lang="ts">
import { watchEffect } from "vue";
import { useRouter } from "vue-router";
import VisitorIntro from "../components/Home/VisitorIntro.vue";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";

// only for visitors, your own profile is the front page when logged in
const router = useRouter();
const { authenticatedUser, loadingAuthenticatedUser } = useAuthenticatedUser();

watchEffect(() => {
  if (authenticatedUser.value) {
    router.replace(`/user/${authenticatedUser.value.id}`);
  }
});
</script>

<template>
  <div v-if="loadingAuthenticatedUser || authenticatedUser" class="text-center">
    <div class="spinner-border" role="status"></div>
  </div>
  <VisitorIntro v-else />
</template>
