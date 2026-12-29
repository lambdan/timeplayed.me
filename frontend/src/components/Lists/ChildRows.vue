<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import CalendarBasic from "../CalendarBasic.vue";
import PlaytimeCell from "../Misc/PlaytimeCell.vue";
import FamilyRowName from "./FamilyRowName.vue";
// rows for its children are this same component, one level deeper
import ChildRows from "./ChildRows.vue";
import { useExpanded } from "../../composables/useExpanded";
import {
  familyStats,
  playedFamilyRows,
  type FamilyFilters,
  type FamilyKind,
  type FamilyRow,
} from "../../utils.family";

// table rows for the played children of a game or platform, each with the playtime of its
// own children included, and a row for the parent itself (without children) so the rows
// add up to its total. The ones with children can be expanded to show them under it
const props = withDefaults(
  defineProps<{
    kind: FamilyKind;
    parent: FamilyRow;
    depth: number;
    /** same filters as the list the rows are in, e.g. its date range */
    filters?: FamilyFilters;
    /** for TopList: an empty rank cell, name and playtime only */
    compact?: boolean;
    /** the most played in the list, for bars */
    mostSeconds?: number;
  }>(),
  { filters: () => ({}) },
);
const emit = defineEmits<{ loaded: [rows: number] }>();

const rows = ref<FamilyRow[]>([]);
const loading = ref(true);
const error = ref(false);
const { expanded, setExpanded } = useExpanded();
// the ones with more than themselves played (see playedFamilyRow)
const expandable = ref(new Set<number>());
// less in the compact list, it's in a narrow column
const indent = props.compact ? 0.75 : 1.5;
// compact: rank, name, playtime. otherwise name, playtime, users, last played
const columns = computed(() => (props.compact ? 3 : 4));

onMounted(async () => {
  const { kind, parent, filters } = props;
  try {
    const [children, parentOnly] = await Promise.all([
      familyStats(kind, parent.children_ids, filters, true),
      familyStats(kind, [parent.id], filters),
    ]);
    const played = children
      .filter((c) => c.stats.seconds > 0)
      .sort((a, b) => b.stats.seconds - a.stats.seconds);
    // like in the most played list: the one child that was played, and no arrow
    // when only the row itself was
    const shown = await playedFamilyRows(kind, played, filters);
    const shownRows = shown.map((s) => s.row);
    expandable.value = new Set(
      shown.filter((s) => s.expandable).map((s) => s.row.id),
    );
    // the parent's own playtime, among the children by playtime
    const own = parentOnly[0];
    if (own && own.stats.seconds > 0) {
      const i = shownRows.findIndex((r) => r.stats.seconds < own.stats.seconds);
      shownRows.splice(i === -1 ? shownRows.length : i, 0, own);
    }
    rows.value = shownRows;
    emit("loaded", shownRows.length);
  } catch (e) {
    console.error(`Loading child ${kind} failed`, e);
    error.value = true;
  } finally {
    loading.value = false;
  }
});
</script>

<template>
  <tr v-if="loading">
    <td :colspan="columns" class="text-center">
      <div class="spinner-border spinner-border-sm" role="status"></div>
    </td>
  </tr>
  <tr v-else-if="error">
    <td :colspan="columns" class="text-center text-body-secondary">
      Loading failed
    </td>
  </tr>
  <template v-for="row in rows" :key="row.id">
    <tr>
      <td v-if="compact"></td>
      <td :style="{ paddingLeft: `${0.25 + depth * indent}rem` }">
        <FamilyRowName
          :kind="kind"
          :row="row"
          :expandable="expandable.has(row.id)"
          :expanded="expanded.has(row.id)"
          @update:expanded="(value) => setExpanded(row.id, value)"
        />
      </td>
      <PlaytimeCell
        :seconds="row.stats.seconds"
        :mostSeconds="mostSeconds"
        :faded="expanded.has(row.id)"
      />
      <template v-if="!compact">
        <td class="text-end">
          <span :class="{ 'opacity-50': expanded.has(row.id) }">{{
            row.stats.user_count
          }}</span>
        </td>
        <td class="text-end text-nowrap d-none d-md-table-cell">
          <span :class="{ 'opacity-50': expanded.has(row.id) }"
            ><CalendarBasic
              v-if="row.stats.last_activity"
              :date="row.stats.last_activity"
              :showIcon="false"
          /></span>
        </td>
      </template>
    </tr>
    <ChildRows
      v-if="expanded.has(row.id)"
      :kind="kind"
      :parent="row"
      :depth="depth + 1"
      :filters="filters"
      :compact="compact"
      :mostSeconds="mostSeconds"
    />
  </template>
</template>
