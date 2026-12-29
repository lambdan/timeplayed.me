import { computed, effectScope, ref, watch } from "vue";
import type { AuthenticatedUser } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import { useApiToken } from "./useApiToken";

const SAVED_USER_KEY = "authenticated-user";

const { token, setApiToken, clearApiToken } = useApiToken();
// starts as the user from the tab's previous page load, so pages don't have to wait for whoAmI.
// it can be outdated until whoAmI responds
const authenticatedUser = ref(readSavedUser());
// only for showing admin stuff, the backend checks the permission on every admin request
const isAdmin = computed(
  () => !!authenticatedUser.value?.permissions.includes("admin"),
);
const loadingAuthenticatedUser = ref(false);
let initialized = false;

function readSavedUser(): AuthenticatedUser | undefined {
  try {
    const saved = JSON.parse(sessionStorage.getItem(SAVED_USER_KEY) ?? "null");
    // another tab can have logged in as someone else
    return saved?.token === token.value ? saved?.user : undefined;
  } catch {
    return undefined;
  }
}

function setAuthenticatedUser(user: AuthenticatedUser | undefined) {
  // pages watch the user, so only replace it when something changed
  if (JSON.stringify(user) !== JSON.stringify(authenticatedUser.value)) {
    authenticatedUser.value = user;
  }
  if (user) {
    sessionStorage.setItem(
      SAVED_USER_KEY,
      JSON.stringify({ token: token.value, user }),
    );
  } else {
    sessionStorage.removeItem(SAVED_USER_KEY);
  }
}

async function refreshAuthenticatedUser() {
  const requestedToken = token.value;
  if (!requestedToken) {
    setAuthenticatedUser(undefined);
    return;
  }

  try {
    loadingAuthenticatedUser.value = !authenticatedUser.value;
    const user = await TimeplayedAPI.whoAmI(requestedToken);
    // logged out (or in as someone else) while loading
    if (token.value !== requestedToken) return;
    setAuthenticatedUser(user);
  } catch {
    if (token.value === requestedToken) setAuthenticatedUser(undefined);
  } finally {
    loadingAuthenticatedUser.value = false;
  }
}

function ensureInitialized() {
  if (initialized) {
    return;
  }

  initialized = true;
  const scope = effectScope(true);
  scope.run(() => {
    watch(
      token,
      () => {
        refreshAuthenticatedUser();
      },
      { immediate: true },
    );
  });
}

export function useAuthenticatedUser() {
  ensureInitialized();

  async function authenticateWithToken(nextToken: string) {
    const whoAmI = await TimeplayedAPI.whoAmI(nextToken);
    setApiToken(nextToken);
    setAuthenticatedUser(whoAmI);
    return whoAmI;
  }

  function logoutSession() {
    clearApiToken();
    setAuthenticatedUser(undefined);
  }

  /** resolves once the logged in user (if any) is loaded */
  async function waitForAuthenticatedUser() {
    if (!loadingAuthenticatedUser.value) return;
    await new Promise<void>((resolve) => {
      const stop = watch(loadingAuthenticatedUser, (loading) => {
        if (!loading) {
          stop();
          resolve();
        }
      });
    });
  }

  return {
    authenticatedUser,
    waitForAuthenticatedUser,
    isAdmin,
    loadingAuthenticatedUser,
    refreshAuthenticatedUser,
    authenticateWithToken,
    logoutSession,
  };
}
