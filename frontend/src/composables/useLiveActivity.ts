import { effectScope, ref, watch } from "vue";
import { TimeplayedAPI } from "../api.client";
import type { LiveActivity } from "../api.models";
import { useApiToken } from "./useApiToken";

// how often to check, so a session started or stopped on another device shows up
const POLL_MS = 30 * 1000;

// shared by everything on the page (navbar, front page, manual tracking)
const { token } = useApiToken();
const liveActivity = ref<LiveActivity | null>(null);
let initialized = false;

async function refreshLiveActivity() {
  const t = token.value;
  if (!t) {
    liveActivity.value = null;
    return;
  }
  try {
    const live = await TimeplayedAPI.getLiveActivity(t);
    // the token may have changed while waiting
    if (t === token.value) {
      liveActivity.value = live;
    }
  } catch {
    // keep what we have, the next check tries again
  }
}

function ensureInitialized() {
  if (initialized) return;
  initialized = true;

  const scope = effectScope(true);
  scope.run(() => {
    watch(token, refreshLiveActivity, { immediate: true });
  });
  // hidden tabs don't check, they check when they're shown again
  window.setInterval(() => {
    if (document.visibilityState === "visible") {
      refreshLiveActivity();
    }
  }, POLL_MS);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      refreshLiveActivity();
    }
  });
}

/** the logged in user's running manual tracking session, if any */
export function useLiveActivity() {
  ensureInitialized();
  return { liveActivity, refreshLiveActivity };
}
