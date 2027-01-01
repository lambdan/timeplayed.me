import { ref } from "vue";
import { TimeplayedAPI } from "../api.client";
import type { Recap } from "../api.models";

/** how long a released recap is marked as new */
const NEW_MS = 30 * 24 * 60 * 60 * 1000;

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

export function isNewRecap(recap: Recap): boolean {
  return Date.now() - recap.released < NEW_MS;
}

/** released recaps, newest first */
export function useRecaps() {
  load().catch(() => {});

  /** fetch them again, after releasing or unreleasing one */
  function reload(): Promise<Recap[]> {
    loading = undefined;
    return load();
  }

  return { recaps, load, reload };
}
