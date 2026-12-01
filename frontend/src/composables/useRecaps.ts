import { computed, ref } from "vue";
import { TimeplayedAPI } from "../api.client";
import type { Recap } from "../api.models";

/** how long the front page announces a newly released recap */
const ANNOUNCE_MS = 30 * 24 * 60 * 60 * 1000;

// shared by everything on the page, so it's only fetched once
const recaps = ref<Recap[]>();
let loading: Promise<Recap[]> | undefined;

function load(): Promise<Recap[]> {
  loading ??= TimeplayedAPI.getRecaps()
    .then((r) => (recaps.value = r))
    .catch((e) => {
      loading = undefined; // try again next time
      throw e;
    });
  return loading;
}

/** the newest recap, while it's new enough to announce */
const announced = computed(() => {
  const newest = recaps.value?.[0];
  if (newest && Date.now() - newest.released < ANNOUNCE_MS) {
    return newest;
  }
  return undefined;
});

/** released recaps, newest first */
export function useRecaps() {
  load().catch(() => {});

  /** fetch them again, after releasing or unreleasing one */
  function reload(): Promise<Recap[]> {
    loading = undefined;
    return load();
  }

  return { recaps, load, reload, announced };
}
