<script setup lang="ts">
import { computed, ref } from "vue";
import { AdminAPI } from "../../admin.client";
import { useRecaps } from "../../composables/useRecaps";
import { useAuthenticatedUser } from "../../composables/useAuthenticatedUser";
import { iso8601Date } from "../../utils";

// the first year with a recap
const FIRST_YEAR = 2025;

const { recaps, reload } = useRecaps();
const { authenticatedUser } = useAuthenticatedUser();
const error = ref("");

// every year so far, newest first
const years = computed(() => {
  const res = [];
  for (let y = new Date().getFullYear(); y >= FIRST_YEAR; y--) {
    res.push({ year: y, recap: recaps.value?.find((r) => r.year === y) });
  }
  return res;
});

// both reload the recaps, so the rest of the page sees the change too
async function call(fn: () => Promise<unknown>) {
  try {
    error.value = "";
    await fn();
    await reload();
  } catch (e: any) {
    error.value = e.message;
  }
}

const release = (year: number) => call(() => AdminAPI.releaseRecap(year));
const unrelease = (year: number) => call(() => AdminAPI.unreleaseRecap(year));
</script>

<template>
  <div>
    <div v-if="error" class="alert alert-danger">{{ error }}</div>
    <p class="text-body-secondary small">
      A released recap is linked from users' pages, and announced to each user
      on their own profile for 30 days. Before that only admins can see it.
    </p>
    <table class="table table-sm align-middle">
      <thead>
        <tr>
          <th>Year</th>
          <th>Released</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="{ year, recap } in years" :key="year">
          <td>{{ year }}</td>
          <td>
            <template v-if="recap">{{ iso8601Date(recap.released) }}</template>
            <span v-else class="text-body-secondary">Not released</span>
          </td>
          <td class="text-end text-nowrap">
            <a
              v-if="authenticatedUser"
              :href="`/user/${authenticatedUser.id}/recap/${year}`"
              class="btn btn-outline-secondary btn-sm me-2"
              >Yours</a
            >
            <button
              v-if="recap"
              class="btn btn-outline-danger btn-sm"
              @click="unrelease(year)"
            >
              Unrelease
            </button>
            <button
              v-else
              class="btn btn-success btn-sm"
              @click="release(year)"
            >
              Release
            </button>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
