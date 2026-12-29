<script setup lang="ts">
import type { PlatformWithStats, User } from "../../api.models";
import ChildPlatformsRows from "./ChildPlatformsRows.vue";

// the children of a platform as a tree, each with the playtime of its own children included
defineProps<{
  platform: PlatformWithStats;
  /** only this user's playtime, without the Users column */
  user?: User;
}>();
defineEmits<{ loaded: [rows: number] }>();
</script>

<template>
  <div class="card">
    <h2 class="card-header">Breakdown</h2>
    <div class="card-body">
      <table class="table table-sm table-hover align-middle mb-0">
        <thead>
          <tr>
            <th>Platform</th>
            <th class="text-end">Playtime</th>
            <th v-if="!user" class="text-end">Users</th>
            <th class="text-end d-none d-md-table-cell">Last played</th>
          </tr>
        </thead>
        <tbody>
          <ChildPlatformsRows
            :parent="platform"
            :depth="0"
            @loaded="(rows) => $emit('loaded', rows)"
            :filters="user ? { user: user.id } : undefined"
          />
        </tbody>
      </table>
    </div>
  </div>
</template>
