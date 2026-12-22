<script setup lang="ts">
import { onMounted, ref } from "vue";
import pkg from "../../package.json";
import { TimeplayedAPI } from "../api.client";
const FRONTEND_VERSION = pkg.version;
const BACKEND_VERSION = ref("...");

onMounted(async () => {
  const minute = new Date().toISOString().slice(0, 16);
  const versionKey = `timeplayed_version_${minute}`;
  const sessionStorageVersion = sessionStorage.getItem(versionKey);
  if (sessionStorageVersion) {
    BACKEND_VERSION.value = sessionStorageVersion;
    return;
  }
  const info = await TimeplayedAPI.info();
  BACKEND_VERSION.value = info.version;
  sessionStorage.setItem(versionKey, info.version);
});
</script>

<template>
  <footer class="footer text-center">
    <small class="text-muted">
      <a
        class="text-muted"
        style="text-decoration: none"
        href="https://github.com/lambdan/timeplayed.me"
      >
        <i class="bi bi-github"></i
      ></a>
      / frontend {{ FRONTEND_VERSION }} /
      <a style="text-decoration: none" class="text-muted" href="/api/docs"
        >backend {{ BACKEND_VERSION }}</a
      >
      /
      <RouterLink style="text-decoration: none" class="text-muted" to="/privacy"
        >privacy</RouterLink
      >
    </small>
  </footer>
</template>
