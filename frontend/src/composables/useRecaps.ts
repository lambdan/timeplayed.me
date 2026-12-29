import { computed, ref } from "vue";
import { TimeplayedAPI } from "../api.client";
import type { Recap } from "../api.models";

/** how long your own profile announces a newly released recap */
const ANNOUNCE_MS = 30 * 24 * 60 * 60 * 1000;
// the year whose announcement was closed, so it stays closed
const DISMISSED_KEY = "recapAnnouncementDismissed";
const dismissedYear = ref(Number(localStorage.getItem(DISMISSED_KEY)));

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
  if (
    newest &&
    newest.year !== dismissedYear.value &&
    Date.now() - newest.released < ANNOUNCE_MS
  ) {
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

  function dismissAnnouncement() {
    const year = announced.value?.year;
    if (!year) return;
    dismissedYear.value = year;
    localStorage.setItem(DISMISSED_KEY, String(year));
  }

  return { recaps, load, reload, announced, dismissAnnouncement };
}
