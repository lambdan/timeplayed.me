import { ref } from "vue";

/** which rows of a list are expanded, by id */
export function useExpanded() {
  const expanded = ref(new Set<number>());

  function setExpanded(id: number, value: boolean) {
    if (value) {
      expanded.value.add(id);
    } else {
      expanded.value.delete(id);
    }
  }

  return { expanded, setExpanded };
}
