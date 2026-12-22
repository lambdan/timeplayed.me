<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  AdminAPI,
  type AdminDiscordHistory,
  type AdminDiscordMember,
  type AdminPermission,
  type AdminTokenInfo,
  type AdminUser,
  type AdminUserDetails,
} from "../../admin.client";
import { formatDate, timeAgo } from "../../utils";
import AdminHistory from "./AdminHistory.vue";
import AdminSectionTabs from "./AdminSectionTabs.vue";
import AdminUnsaved from "./AdminUnsaved.vue";
import { useUnsavedChanges } from "../../composables/useUnsavedChanges";
import { useAuthenticatedUser } from "../../composables/useAuthenticatedUser";

const PAGE_SIZE = 100;

// listed in this order, so the default ones line up from row to row
const PERMISSION_BADGES: Record<string, string> = {
  commands: "text-bg-primary",
  manual_activity: "text-bg-success",
  discord_tracking: "text-white",
  admin: "text-bg-danger",
  quarantined: "text-bg-warning",
  developer: "text-bg-dark",
};
const DISCORD_BLURPLE = "#5865F2";
const badgeOrder = Object.keys(PERMISSION_BADGES);

function sortedPermissions(permissions: string[]) {
  const rank = (p: string) =>
    badgeOrder.includes(p) ? badgeOrder.indexOf(p) : badgeOrder.length;
  return [...permissions].sort(
    (a, b) => rank(a) - rank(b) || a.localeCompare(b),
  );
}

const route = useRoute();
const router = useRouter();
const { logoutSession } = useAuthenticatedUser();

const users = ref<AdminUser[]>([]);
const hasMore = ref(false);
const search = ref("");
const allPermissions = ref<AdminPermission[]>([]);
const error = ref("");

const selected = ref<AdminUserDetails>();
const permissions = ref<string[]>([]);
const permissionGroups = computed(() => [
  {
    label: "Set by admins",
    permissions: allPermissions.value.filter((p) => !p.user_setting),
  },
  {
    label: "User settings",
    permissions: allPermissions.value.filter((p) => p.user_setting),
  },
]);
/** ticked or unticked, but not saved */
function permissionChanged(name: string) {
  const saved = selected.value?.permissions.includes(name) ?? false;
  return permissions.value.includes(name) !== saved;
}
const unsavedPermissions = computed(() =>
  allPermissions.value
    .filter((p) => permissionChanged(p.name))
    .map((p) => (permissions.value.includes(p.name) ? "+" : "−") + p.name),
);
useUnsavedChanges("permissions", () => unsavedPermissions.value);
const discordId = ref("");
const discordIdChanged = computed(
  () => discordId.value.trim() !== (selected.value?.discord_id ?? ""),
);
useUnsavedChanges("user", () => (discordIdChanged.value ? ["Discord ID"] : []));
// Save shows who the new ID belongs to, Confirm saves it
const confirmingDiscordId = ref(false);
const discordMember = ref<AdminDiscordMember>();
const discordMemberError = ref("");
watch(discordId, () => (confirmingDiscordId.value = false));
const discordHistory = ref<AdminDiscordHistory[]>([]);
// only the newest page is fetched, a full page means there's more
const discordHistoryCount = computed(() =>
  discordHistory.value.length === PAGE_SIZE
    ? `${PAGE_SIZE}+`
    : discordHistory.value.length,
);
const deleteArmed = ref(false);
const message = ref("");
const section = ref("details");
const newUser = ref({ name: "", display_name: "" });
// only shown once, like !token in Discord
const generatedToken = ref("");
const tokens = ref<AdminTokenInfo[]>([]);
// a token id or "all", armed revoke buttons need a second click
const revokeArmed = ref<number | "all">();

async function fetchUsers(append = false) {
  try {
    error.value = "";
    const offset = append ? users.value.length : 0;
    const page = await AdminAPI.getUsers({
      search: search.value.trim(),
      offset,
      limit: PAGE_SIZE,
    });
    users.value = append ? [...users.value, ...page] : page;
    hasMore.value = page.length === PAGE_SIZE;
  } catch (e: any) {
    error.value = e.message;
  }
}

async function loadSelected() {
  const id = parseInt(route.query.id as string);
  deleteArmed.value = false;
  confirmingDiscordId.value = false;
  message.value = "";
  generatedToken.value = "";
  revokeArmed.value = undefined;
  tokens.value = [];
  if (!id) {
    selected.value = undefined;
    return;
  }
  try {
    error.value = "";
    selected.value = await AdminAPI.getUser(id);
    permissions.value = [...selected.value.permissions];
    discordId.value = selected.value.discord_id ?? "";
    discordHistory.value = await AdminAPI.getDiscordHistory(id);
    tokens.value = await AdminAPI.getTokens(id);
  } catch (e: any) {
    error.value = e.message;
  }
}

async function select(id?: number) {
  // cancelled if there are unsaved changes the user wants to keep
  const failure = await router.replace({ query: { tab: "users", id } });
  // the editor is above the list
  if (!failure && id) window.scrollTo({ top: 0, behavior: "smooth" });
}

async function addUser() {
  const name = newUser.value.name.trim();
  if (!name) return;
  try {
    error.value = "";
    const user = await AdminAPI.addUser(
      name,
      newUser.value.display_name.trim() || null,
    );
    newUser.value = { name: "", display_name: "" };
    fetchUsers();
    select(user.id);
  } catch (e: any) {
    error.value = e.message;
  }
}

function revertPermissions() {
  permissions.value = [...(selected.value?.permissions ?? [])];
}

async function savePermissions() {
  if (!selected.value) return;
  try {
    error.value = "";
    selected.value = await AdminAPI.setPermissions(
      selected.value.id,
      permissions.value,
    );
    message.value = "Permissions saved";
    fetchUsers();
  } catch (e: any) {
    error.value = e.message;
  }
}

async function checkDiscordId() {
  if (!discordIdChanged.value) return;
  error.value = "";
  message.value = "";
  discordMember.value = undefined;
  discordMemberError.value = "";
  const id = discordId.value.trim();
  if (id) {
    try {
      discordMember.value = await AdminAPI.getDiscordMember(id);
    } catch (e: any) {
      discordMemberError.value = e.message;
    }
  }
  confirmingDiscordId.value = true;
}

async function saveDiscordId() {
  if (!selected.value) return;
  try {
    error.value = "";
    message.value = "";
    confirmingDiscordId.value = false;
    selected.value = await AdminAPI.setDiscordId(
      selected.value.id,
      discordId.value.trim() || null,
    );
    discordId.value = selected.value.discord_id ?? "";
    message.value = "Discord ID saved";
    fetchUsers();
  } catch (e: any) {
    error.value = e.message;
  }
}

async function generateToken() {
  if (!selected.value) return;
  try {
    error.value = "";
    const id = selected.value.id;
    generatedToken.value = (await AdminAPI.generateToken(id)).token;
    await reloadTokens(id);
  } catch (e: any) {
    error.value = e.message;
  }
}

/** tokens, and the user since history has a line about it */
async function reloadTokens(id: number) {
  tokens.value = await AdminAPI.getTokens(id);
  selected.value = await AdminAPI.getUser(id);
}

const ownSessionInAll = computed(() => tokens.value.some((t) => t.current));
const revokeAllConfirm = computed(() =>
  ownSessionInAll.value
    ? "Really revoke all? This logs you out"
    : `Really revoke all ${tokens.value.length}?`,
);

function revokeLabel(t: AdminTokenInfo) {
  if (revokeArmed.value !== t.id) return "Revoke";
  return t.current ? "Really revoke? This logs you out" : "Really revoke?";
}

async function revokeToken(tokenId: number | "all") {
  if (!selected.value) return;
  if (revokeArmed.value !== tokenId) {
    revokeArmed.value = tokenId;
    return;
  }
  revokeArmed.value = undefined;
  const id = selected.value.id;
  const loggingOut =
    tokenId === "all"
      ? ownSessionInAll.value
      : tokens.value.some((t) => t.id === tokenId && t.current);
  try {
    error.value = "";
    if (tokenId === "all") {
      await AdminAPI.revokeAllTokens(id);
    } else {
      await AdminAPI.revokeToken(id, tokenId);
    }
    if (loggingOut) {
      // this browser's token doesn't work anymore
      logoutSession();
      return;
    }
    await reloadTokens(id);
  } catch (e: any) {
    error.value = e.message;
  }
}

async function deleteUser() {
  if (!selected.value) return;
  if (!deleteArmed.value) {
    deleteArmed.value = true;
    return;
  }
  try {
    error.value = "";
    await AdminAPI.deleteUser(selected.value.id);
    select(undefined);
    fetchUsers();
  } catch (e: any) {
    error.value = e.message;
  }
}

let searchTimeout: ReturnType<typeof setTimeout>;
watch(search, () => {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => fetchUsers(), 200);
});
watch(() => route.query.id, loadSelected);

onMounted(async () => {
  fetchUsers();
  loadSelected();
  allPermissions.value = await AdminAPI.getPermissions();
});
</script>

<template>
  <div>
    <div v-if="error" class="alert alert-danger">{{ error }}</div>

    <div v-if="selected" class="card mb-3">
      <div class="card-header d-flex align-items-center gap-2">
        <strong class="me-auto">
          {{ selected.display_name }}
          <span class="text-body-secondary">({{ selected.name }})</span>
        </strong>
        <button class="btn-close" @click="select(undefined)"></button>
      </div>
      <div class="card-body p-2 p-md-3">
        <AdminSectionTabs
          v-model="section"
          :tabs="[
            { id: 'details', label: 'Details' },
            {
              id: 'permissions',
              label: 'Permissions',
              unsaved: unsavedPermissions.length,
            },
            { id: 'tokens', label: `Tokens (${tokens.length})` },
            { id: 'history', label: `History (${selected.history.length})` },
            {
              id: 'discord',
              label: `Discord history (${discordHistoryCount})`,
            },
          ]"
        />

        <template v-if="section === 'details'">
          <dl class="row mb-3">
            <dt class="col-sm-3">ID</dt>
            <dd class="col-sm-9">{{ selected.id }}</dd>
            <dt class="col-sm-3">Discord ID</dt>
            <dd class="col-sm-9">
              <div class="input-group input-group-sm">
                <input
                  v-model="discordId"
                  class="form-control font-monospace"
                  :class="{ 'border-warning': discordIdChanged }"
                  inputmode="numeric"
                  placeholder="None"
                  @keydown.enter.prevent="checkDiscordId"
                />
                <button
                  class="btn btn-outline-primary"
                  :disabled="!discordIdChanged || confirmingDiscordId"
                  @click="checkDiscordId"
                >
                  Save
                </button>
              </div>
              <div v-if="confirmingDiscordId" class="card card-body mt-2 p-2">
                <div class="small mb-2">
                  <template v-if="discordId.trim()">
                    Change from
                    <span class="font-monospace">{{
                      selected.discord_id ?? "none"
                    }}</span>
                    to
                    <span class="font-monospace">{{ discordId.trim() }}</span>
                  </template>
                  <template v-else>
                    Remove Discord ID
                    <span class="font-monospace">{{
                      selected.discord_id
                    }}</span>
                  </template>
                </div>
                <div
                  v-if="discordMember"
                  class="d-flex align-items-center gap-2 mb-2"
                >
                  <img
                    :src="discordMember.avatar_url"
                    width="48"
                    height="48"
                    class="rounded-circle"
                    alt=""
                  />
                  <div class="small">
                    <div class="fw-bold">{{ discordMember.display_name }}</div>
                    <div>@{{ discordMember.name }}</div>
                    <div class="text-body-secondary">
                      Account created {{ formatDate(discordMember.created) }}
                    </div>
                    <div
                      v-if="discordMember.joined"
                      class="text-body-secondary"
                    >
                      Joined server {{ formatDate(discordMember.joined) }}
                    </div>
                  </div>
                </div>
                <div v-if="discordMemberError" class="text-danger small mb-2">
                  {{ discordMemberError }}
                </div>
                <div class="d-flex gap-2">
                  <button
                    class="btn btn-primary btn-sm"
                    :disabled="!!discordMemberError"
                    @click="saveDiscordId"
                  >
                    Confirm
                  </button>
                  <button
                    class="btn btn-outline-secondary btn-sm"
                    @click="confirmingDiscordId = false"
                  >
                    Cancel
                  </button>
                </div>
              </div>
              <div v-if="message" class="text-success small">
                {{ message }}
              </div>
            </dd>
            <dt class="col-sm-3">Created</dt>
            <dd class="col-sm-9">{{ formatDate(selected.created) }}</dd>
            <dt class="col-sm-3">Activities</dt>
            <dd class="col-sm-9">
              {{ selected.activity_count }}
              <a :href="`/admin?tab=activities&user=${selected.id}`"
                >(manage)</a
              >
            </dd>
          </dl>
          <div class="d-flex flex-wrap gap-2 mb-3">
            <a
              class="btn btn-outline-secondary btn-sm"
              :href="`/user/${selected.id}`"
              >User page</a
            >
            <button class="btn btn-outline-danger btn-sm" @click="deleteUser">
              {{
                deleteArmed
                  ? `Really delete user and ${selected.activity_count} activities?`
                  : "Delete user"
              }}
            </button>
          </div>
        </template>

        <template v-else-if="section === 'tokens'">
          <div class="d-flex flex-wrap gap-2 mb-3">
            <button
              class="btn btn-outline-secondary btn-sm"
              @click="generateToken"
            >
              Generate token
            </button>
            <button
              v-if="tokens.length"
              class="btn btn-outline-danger btn-sm"
              @click="revokeToken('all')"
            >
              {{ revokeArmed === "all" ? revokeAllConfirm : "Revoke all" }}
            </button>
          </div>
          <div v-if="generatedToken" class="alert alert-info small">
            <input
              class="form-control form-control-sm font-monospace mb-2"
              :value="generatedToken"
              readonly
              @focus="($event.target as HTMLInputElement).select()"
            />
            Only shown once. Use it on the
            <a href="/login" target="_blank">Log in</a> page in a private
            window, logging in here would replace your own session.
          </div>
          <div class="text-body-secondary small mb-2">
            Only a hash of each token is stored, so the tokens themselves can't
            be shown.
          </div>
          <div v-if="tokens.length === 0" class="text-body-secondary">
            No tokens
          </div>
          <table v-else class="table table-sm align-middle small">
            <thead>
              <tr>
                <th>ID</th>
                <th>Created</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in tokens" :key="t.id">
                <td>
                  {{ t.id }}
                  <span v-if="t.current" class="badge text-bg-info"
                    >this session</span
                  >
                </td>
                <td class="text-nowrap">{{ formatDate(t.created) }}</td>
                <td class="text-end">
                  <button
                    class="btn btn-outline-danger btn-sm"
                    @click="revokeToken(t.id)"
                  >
                    {{ revokeLabel(t) }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </template>

        <template v-else-if="section === 'permissions'">
          <div
            v-for="group in permissionGroups"
            :key="group.label"
            class="mb-3"
          >
            <h6>{{ group.label }}</h6>
            <div
              v-for="p in group.permissions"
              :key="p.name"
              class="form-check"
            >
              <input
                :id="`perm-${p.name}`"
                v-model="permissions"
                class="form-check-input"
                type="checkbox"
                :value="p.name"
                :class="{ 'border-warning': permissionChanged(p.name) }"
              />
              <label class="form-check-label" :for="`perm-${p.name}`">
                {{ p.name }}
                <span class="text-body-secondary small">
                  - {{ p.description }}</span
                >
              </label>
            </div>
          </div>
          <div class="d-flex flex-wrap align-items-center gap-2 mb-3">
            <button class="btn btn-primary btn-sm" @click="savePermissions">
              Save permissions
            </button>
            <AdminUnsaved
              :labels="unsavedPermissions"
              @revert="revertPermissions"
            />
            <span v-if="message" class="text-success small">{{ message }}</span>
          </div>
        </template>

        <AdminHistory
          v-else-if="section === 'history'"
          :history="selected.history"
        />

        <template v-else-if="section === 'discord'">
          <div class="text-body-secondary small mb-2">
            Last 30 days, newest first
          </div>
          <div v-if="discordHistory.length === 0" class="text-body-secondary">
            No Discord history
          </div>
          <div v-else class="table-responsive">
            <table class="table table-sm small">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Event</th>
                  <th>Message</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="e in discordHistory" :key="e.id">
                  <td class="text-nowrap">{{ formatDate(e.timestamp) }}</td>
                  <td class="text-nowrap">{{ e.event }}</td>
                  <td class="font-monospace text-break">{{ e.message }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </div>
    </div>

    <div class="row g-2 mb-2">
      <div class="col-12 col-md-5">
        <input
          v-model="search"
          class="form-control"
          type="search"
          placeholder="Search users"
        />
      </div>
      <div class="col-12 col-md-7">
        <div class="input-group">
          <input
            v-model="newUser.name"
            class="form-control"
            placeholder="New user name"
            @keydown.enter.prevent="addUser"
          />
          <input
            v-model="newUser.display_name"
            class="form-control"
            placeholder="Display name (optional)"
            @keydown.enter.prevent="addUser"
          />
          <button class="btn btn-outline-primary" @click="addUser">Add</button>
        </div>
      </div>
    </div>
    <div class="table-responsive">
      <table class="table table-hover table-sm align-middle">
        <thead>
          <tr>
            <th>ID</th>
            <th>Name</th>
            <th class="d-none d-md-table-cell">Discord ID</th>
            <th class="d-none d-sm-table-cell">Permissions</th>
            <th class="text-end">Activities</th>
            <th class="text-end">Last active</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="u in users"
            :key="u.id"
            role="button"
            :class="{ 'table-active': selected?.id === u.id }"
            @click="select(u.id)"
          >
            <td>{{ u.id }}</td>
            <td>
              {{ u.display_name }}
              <span class="text-body-secondary small">{{ u.name }}</span>
            </td>
            <td class="d-none d-md-table-cell">{{ u.discord_id ?? "-" }}</td>
            <td class="d-none d-sm-table-cell">
              <span
                v-for="p in sortedPermissions(u.permissions)"
                :key="p"
                class="badge me-1"
                :class="PERMISSION_BADGES[p] ?? 'text-bg-secondary'"
                :style="
                  p === 'discord_tracking'
                    ? { backgroundColor: DISCORD_BLURPLE }
                    : {}
                "
                >{{ p }}</span
              >
            </td>
            <td class="text-end">{{ u.activity_count }}</td>
            <td
              class="text-end text-nowrap"
              :title="formatDate(u.last_active ?? undefined)"
            >
              {{ u.last_active ? timeAgo(u.last_active, true) : "-" }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <button
      v-if="hasMore"
      class="btn btn-outline-secondary btn-sm"
      @click="fetchUsers(true)"
    >
      Load more
    </button>
  </div>
</template>
