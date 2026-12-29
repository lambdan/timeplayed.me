<script setup lang="ts">
import type { FamilyKind, FamilyRow } from "../../utils.family";
import ChildRows from "./ChildRows.vue";

// the children of a game or platform as a tree, each with the playtime of its own children included
defineProps<{
  kind: FamilyKind;
  parent: FamilyRow;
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
            <th>{{ kind === "games" ? "Game" : "Platform" }}</th>
            <th class="text-end">Playtime</th>
            <th class="text-end">Users</th>
            <th class="text-end d-none d-md-table-cell">Last played</th>
          </tr>
        </thead>
        <tbody>
          <ChildRows
            :kind="kind"
            :parent="parent"
            :depth="0"
            @loaded="(rows) => $emit('loaded', rows)"
          />
        </tbody>
      </table>
    </div>
  </div>
</template>
