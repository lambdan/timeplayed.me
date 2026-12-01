<script setup lang="ts">
import { computed } from "vue";
import {
  onBeforeRouteLeave,
  onBeforeRouteUpdate,
  useRoute,
  useRouter,
} from "vue-router";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";
import { confirmDiscard } from "../composables/useUnsavedChanges";
import AdminCovers from "../components/Admin/AdminCovers.vue";
import AdminUsers from "../components/Admin/AdminUsers.vue";
import AdminGames from "../components/Admin/AdminGames.vue";
import AdminActivities from "../components/Admin/AdminActivities.vue";
import AdminPlatforms from "../components/Admin/AdminPlatforms.vue";
import AdminPlaying from "../components/Admin/AdminPlaying.vue";
import AdminMaintenance from "../components/Admin/AdminMaintenance.vue";
import AdminRecaps from "../components/Admin/AdminRecaps.vue";

// covers first, it's what's used the most
const TABS = [
  { id: "covers", label: "Covers", icon: "bi-image" },
  { id: "users", label: "Users", icon: "bi-people-fill" },
  { id: "games", label: "Games", icon: "bi-controller" },
  { id: "activities", label: "Activities", icon: "bi-clock-history" },
  { id: "platforms", label: "Platforms", icon: "bi-display" },
  { id: "playing", label: "Playing now", icon: "bi-broadcast" },
  { id: "recaps", label: "Recaps", icon: "bi-calendar-check" },
  { id: "maintenance", label: "Maintenance", icon: "bi-tools" },
];

const route = useRoute();
const router = useRouter();
const { isAdmin, loadingAuthenticatedUser } = useAuthenticatedUser();

const tab = computed(() => {
  const t = route.query.tab;
  return TABS.some((x) => x.id === t) ? (t as string) : "covers";
});

function selectTab(id: string) {
  router.replace({ query: { tab: id } });
}

// opening another editor or tab throws away what's in the current editor
onBeforeRouteUpdate((to, from) => {
  const editorChanges =
    to.query.tab !== from.query.tab || to.query.id !== from.query.id;
  if (editorChanges) return confirmDiscard();
});
onBeforeRouteLeave(() => confirmDiscard());
</script>

<template>
  <div class="card">
    <h1 class="card-header">Admin</h1>
    <div class="card-body p-2 p-md-3">
      <div v-if="loadingAuthenticatedUser" class="text-body-secondary">
        Loading...
      </div>
      <div v-else-if="!isAdmin" class="alert alert-warning mb-0">
        Admin permission required.
        <a href="/login">Log in</a> with an admin account.
      </div>
      <template v-else>
        <ul class="nav nav-tabs mb-3 flex-nowrap overflow-x-auto">
          <li v-for="t in TABS" :key="t.id" class="nav-item">
            <a
              class="nav-link text-nowrap"
              :class="{ active: tab === t.id }"
              href="#"
              @click.prevent="selectTab(t.id)"
            >
              <i class="bi" :class="t.icon"></i> {{ t.label }}
            </a>
          </li>
        </ul>
        <AdminCovers v-if="tab === 'covers'" />
        <AdminUsers v-else-if="tab === 'users'" />
        <AdminGames v-else-if="tab === 'games'" />
        <AdminActivities v-else-if="tab === 'activities'" />
        <AdminPlatforms v-else-if="tab === 'platforms'" />
        <AdminPlaying v-else-if="tab === 'playing'" />
        <AdminRecaps v-else-if="tab === 'recaps'" />
        <AdminMaintenance v-else-if="tab === 'maintenance'" />
      </template>
    </div>
  </div>
</template>
