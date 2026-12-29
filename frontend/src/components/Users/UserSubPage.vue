<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import DiscordAvatar from "../DiscordAvatar.vue";
import LoginPrompt from "../Misc/LoginPrompt.vue";
import type { UserWithStats } from "../../api.models";
import { TimeplayedAPI } from "../../api.client";
import { usePageTitle } from "../../composables/usePageTitle";
import { useAuthenticatedUser } from "../../composables/useAuthenticatedUser";

// a page with everything of one kind for the user in the url, like /user/1/games.
// the slot gets the user once they're loaded, visitors only get the login prompt
const props = defineProps<{
  /** for the page title, like "games" */
  what: string;
}>();

const route = useRoute();
const setTitle = usePageTitle();
const { authenticatedUser, waitForAuthenticatedUser } = useAuthenticatedUser();
const needsLogin = ref(false);
const user = ref<UserWithStats>();
// also private users, to everyone but themselves
const notFound = ref(false);

onMounted(async () => {
  await waitForAuthenticatedUser();
  if (!authenticatedUser.value) {
    needsLogin.value = true;
    return;
  }
  try {
    user.value = await TimeplayedAPI.getUserStats(
      parseInt(route.params.id as string),
    );
  } catch {
    notFound.value = true;
    return;
  }
  setTitle(`${user.value.display_name}'s ${props.what}`);
});
</script>

<template>
  <LoginPrompt v-if="needsLogin" />
  <p v-else-if="notFound" class="text-center">User not found</p>
  <div v-else-if="!user" class="text-center">
    <div class="spinner-border" role="status"></div>
  </div>
  <template v-else>
    <h1 class="h3 d-flex align-items-center gap-2 mb-3">
      <DiscordAvatar :user="user" :maxWidth="40" />
      <a
        :href="`/user/${user.id}`"
        class="link-underline link-underline-opacity-0 text-break"
        >{{ user.display_name }}</a
      >
    </h1>
    <slot :user="user" />
  </template>
</template>
