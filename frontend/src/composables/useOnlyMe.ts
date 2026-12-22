import { computed, ref, watch } from "vue";
import { useAuthenticatedUser } from "./useAuthenticatedUser";

// the navbar's Everyone | Me toggle, remembered between visits
const STORAGE_KEY = "onlyMe";

const { authenticatedUser } = useAuthenticatedUser();
const chosen = ref(localStorage.getItem(STORAGE_KEY) === "1");
watch(chosen, (value) => localStorage.setItem(STORAGE_KEY, value ? "1" : "0"));

const quarantined = computed(
  () => !!authenticatedUser.value?.permissions.includes("quarantined"),
);
// private and quarantined users are left out of everything public, themselves too, so Everyone wouldn't have them
const forcedByPrivate = computed(() =>
  ["private", "quarantined"].some((p) =>
    authenticatedUser.value?.permissions.includes(p),
  ),
);
const onlyMe = computed({
  get: () =>
    !!authenticatedUser.value && (chosen.value || forcedByPrivate.value),
  set: (value) => (chosen.value = value),
});
/** the user filter for the lists that follow the toggle, undefined for everyone */
const me = computed(() => (onlyMe.value ? authenticatedUser.value : undefined));

export function useOnlyMe() {
  return { onlyMe, forcedByPrivate, quarantined, me };
}
