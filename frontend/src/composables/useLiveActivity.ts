import { effectScope, ref, watch } from "vue";
import { TimeplayedAPI } from "../api.client";
import type { DiscordPlaying, LiveActivity } from "../api.models";
import { useApiToken } from "./useApiToken";

// how often to check, so a session started or stopped on another device shows up
const POLL_MS = 30 * 1000;

// shared by everything on the page (the playing banner, manual tracking)
const { token } = useApiToken();
const liveActivity = ref<LiveActivity | null>(null);
const discordPlaying = ref<DiscordPlaying[]>([]);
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

async function refreshDiscordPlaying() {
  const t = token.value;
  if (!t) {
    discordPlaying.value = [];
    return;
  }
  try {
    const playing = await TimeplayedAPI.getOwnDiscordPlaying(t);
    if (t === token.value) {
      discordPlaying.value = playing;
    }
  } catch {
    // keep what we have, the next check tries again
  }
}

function refresh() {
  refreshLiveActivity();
  refreshDiscordPlaying();
}

function ensureInitialized() {
  if (initialized) return;
  initialized = true;

  const scope = effectScope(true);
  scope.run(() => {
    watch(token, refresh, { immediate: true });
  });
  // hidden tabs don't check, they check when they're shown again
  window.setInterval(() => {
    if (document.visibilityState === "visible") {
      refresh();
    }
  }, POLL_MS);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      refresh();
    }
  });
}

/** what the logged in user is playing: their manual tracking session, and what Discord sees */
export function useLiveActivity() {
  ensureInitialized();
  return { liveActivity, discordPlaying, refreshLiveActivity };
}
