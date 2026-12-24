<script setup lang="ts">
import { ref } from "vue";
import {
  AdminAPI,
  type AdminActivity,
  type AdminFamilyOverlap,
  type AdminOverlapGroup,
} from "../../admin.client";
import { useLookups } from "../../composables/useLookups";
import { formatDuration } from "../../utils";

const PREVIEW_GROUPS = 20;
// the longest the backend stores (MAXIMUM_SESSION_LENGTH)
const MAX_HOURS = 16;

const lookups = useLookups();

const error = ref("");
const overlaps = ref<AdminOverlapGroup[]>();
const familyOverlaps = ref<AdminFamilyOverlap[]>();
const overlapsMessage = ref("");
const tooLong = ref<AdminActivity[]>();
const tooLongMessage = ref("");
const refreshMessage = ref("");

async function call<T>(fn: () => Promise<T>): Promise<T | undefined> {
  try {
    error.value = "";
    return await fn();
  } catch (e: any) {
    error.value = e.message;
  }
}

async function findOverlaps() {
  overlapsMessage.value = "";
  overlaps.value = await call(() => AdminAPI.getOverlaps());
  familyOverlaps.value = await call(() => AdminAPI.getFamilyOverlaps());
}

// merged first, so the trimming sees the merged activities
async function fixOverlaps() {
  const merged = await call(() => AdminAPI.mergeOverlaps());
  if (!merged) return;
  const trimmed = await call(() => AdminAPI.trimFamilyOverlaps());
  overlaps.value = undefined;
  familyOverlaps.value = undefined;
  overlapsMessage.value = `Merged ${merged.groups} groups, ${merged.removed} activities removed`;
  if (trimmed) {
    overlapsMessage.value += `. Trimmed ${trimmed.trimmed} parent game activities by ${formatDuration(trimmed.seconds)}`;
  }
}

async function findTooLong() {
  tooLongMessage.value = "";
  tooLong.value = await call(() => AdminAPI.getTooLong());
}

async function cutTooLong() {
  const result = await call(() => AdminAPI.cutTooLong());
  if (!result) return;
  tooLong.value = undefined;
  tooLongMessage.value = `Cut ${result.cut} activities, ${formatDuration(result.seconds)} removed`;
}

async function refreshSearch() {
  refreshMessage.value = "Refreshing...";
  refreshMessage.value = (await call(() => AdminAPI.refreshSearch())) ?? "";
}
</script>

<template>
  <div>
    <div v-if="error" class="alert alert-danger">{{ error }}</div>

    <h5>Overlapping activities</h5>
    <p class="text-body-secondary small">
      Activities with the same user, game and platform that overlap in time.
      Merging keeps the longest one, spanning from the earliest start to the
      latest end.
    </p>
    <p class="text-body-secondary small">
      Parent game activities that overlap a child game's (same user and
      platform), like GTA V while playing a FiveM server. The child keeps the
      time, it's removed from the parent's activity.
    </p>
    <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
      <button class="btn btn-outline-primary btn-sm" @click="findOverlaps">
        Find overlaps
      </button>
      <button
        v-if="overlaps?.length || familyOverlaps?.length"
        class="btn btn-danger btn-sm"
        @click="fixOverlaps"
      >
        Fix all
      </button>
      <span v-if="overlapsMessage" class="text-success small">{{
        overlapsMessage
      }}</span>
    </div>
    <div v-if="overlaps" class="mb-4">
      <div v-if="overlaps.length === 0" class="text-body-secondary">
        No overlapping activities
      </div>
      <template v-else>
        <div class="small mb-1">
          {{ overlaps.length }} groups,
          {{ overlaps.reduce((n, g) => n + g.remove_ids.length, 0) }}
          activities would be removed
        </div>
        <ul class="small">
          <li v-for="g in overlaps.slice(0, PREVIEW_GROUPS)" :key="g.keep_id">
            keep
            <a :href="`/admin?tab=activities&id=${g.keep_id}`"
              >#{{ g.keep_id }}</a
            >, remove
            <template v-for="(id, i) in g.remove_ids" :key="id">
              <template v-if="i > 0">, </template>
              <a :href="`/admin?tab=activities&id=${id}`">#{{ id }}</a>
            </template>
          </li>
          <li v-if="overlaps.length > PREVIEW_GROUPS">
            ...and {{ overlaps.length - PREVIEW_GROUPS }} more
          </li>
        </ul>
      </template>
    </div>
    <div v-if="familyOverlaps" class="mb-4">
      <div v-if="familyOverlaps.length === 0" class="text-body-secondary">
        No parent and child games overlapping
      </div>
      <template v-else>
        <div class="small mb-1">
          {{ familyOverlaps.length }} parent game activities overlapping child
          games, trimmed by
          {{
            formatDuration(familyOverlaps.reduce((n, o) => n + o.seconds, 0))
          }}
        </div>
        <ul class="small">
          <li
            v-for="o in familyOverlaps.slice(0, PREVIEW_GROUPS)"
            :key="o.parent_id"
          >
            trim
            <a :href="`/admin?tab=activities&id=${o.parent_id}`"
              >#{{ o.parent_id }}</a
            >
            by {{ formatDuration(o.seconds) }}, around
            <template v-for="(id, i) in o.child_ids" :key="id">
              <template v-if="i > 0">, </template>
              <a :href="`/admin?tab=activities&id=${id}`">#{{ id }}</a>
            </template>
          </li>
          <li v-if="familyOverlaps.length > PREVIEW_GROUPS">
            ...and {{ familyOverlaps.length - PREVIEW_GROUPS }} more
          </li>
        </ul>
      </template>
    </div>

    <h5 class="mt-4">Too long activities</h5>
    <p class="text-body-secondary small">
      Activities longer than {{ MAX_HOURS }} hours, from before that was the
      limit. Cutting keeps the first {{ MAX_HOURS }} hours, the old length stays
      in the activity's history. Users with the long_sessions permission are
      left out.
    </p>
    <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
      <button class="btn btn-outline-primary btn-sm" @click="findTooLong">
        Find too long
      </button>
      <button
        v-if="tooLong?.length"
        class="btn btn-danger btn-sm"
        @click="cutTooLong"
      >
        Cut all to {{ MAX_HOURS }} hours
      </button>
      <span v-if="tooLongMessage" class="text-success small">{{
        tooLongMessage
      }}</span>
    </div>
    <div v-if="tooLong" class="mb-4">
      <div v-if="tooLong.length === 0" class="text-body-secondary">
        No activities longer than {{ MAX_HOURS }} hours
      </div>
      <template v-else>
        <div class="small mb-1">{{ tooLong.length }} activities</div>
        <ul class="small">
          <li v-for="a in tooLong" :key="a.id">
            <a :href="`/admin?tab=activities&id=${a.id}`">#{{ a.id }}</a>
            {{ formatDuration(a.seconds) }},
            {{ lookups.game(a.game_id)?.name ?? `game #${a.game_id}` }},
            {{ lookups.user(a.user_id)?.display_name ?? `user #${a.user_id}` }}
          </li>
        </ul>
      </template>
    </div>

    <h5 class="mt-4">Search index</h5>
    <p class="text-body-secondary small">
      Rebuilds the search column of all games, users and platforms.
    </p>
    <div class="d-flex align-items-center gap-2 mb-4">
      <button class="btn btn-outline-primary btn-sm" @click="refreshSearch">
        Refresh search
      </button>
      <span v-if="refreshMessage" class="small">{{ refreshMessage }}</span>
    </div>
  </div>
</template>
