import { computed, ref, watch } from "vue";
import { useAuthenticatedUser } from "./useAuthenticatedUser";

// the navbar's Everyone | Me toggle, remembered between visits
const STORAGE_KEY = "onlyMe";

const { authenticatedUser } = useAuthenticatedUser();
const chosen = ref(localStorage.getItem(STORAGE_KEY) === "1");
watch(chosen, (value) => localStorage.setItem(STORAGE_KEY, value ? "1" : "0"));

// private users are left out of everything public, themselves too, so Everyone wouldn't have them
const forcedByPrivate = computed(
  () => !!authenticatedUser.value?.permissions.includes("private"),
);
const onlyMe = computed({
  get: () =>
    !!authenticatedUser.value && (chosen.value || forcedByPrivate.value),
  set: (value) => (chosen.value = value),
});
/** the user filter for the lists that follow the toggle, undefined for everyone */
const me = computed(() => (onlyMe.value ? authenticatedUser.value : undefined));

export function useOnlyMe() {
  return { onlyMe, forcedByPrivate, me };
}
