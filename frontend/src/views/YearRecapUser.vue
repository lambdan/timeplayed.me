<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { formatDuration } from "../utils";
import { usePageTitle } from "../composables/usePageTitle";
import {
  loadRecap,
  percentChange,
  shortDate,
  type Recap,
} from "../utils.recap";
import type { User } from "../api.models";
import { TimeplayedAPI } from "../api.client";
import DiscordAvatar from "../components/DiscordAvatar.vue";
import LoginPrompt from "../components/Misc/LoginPrompt.vue";
import LoadingBar from "../components/LoadingBar.vue";
import RecapStatTile from "../components/Recap/RecapStatTile.vue";
import RecapTopGames from "../components/Recap/RecapTopGames.vue";
import RecapCalendar from "../components/Recap/RecapCalendar.vue";
import RecapMonths from "../components/Recap/RecapMonths.vue";
import RecapTimeOfDay from "../components/Recap/RecapTimeOfDay.vue";
import RecapMonthStack from "../components/Recap/RecapMonthStack.vue";
import RecapReleaseYears from "../components/Recap/RecapReleaseYears.vue";
import RecapActivityLengths from "../components/Recap/RecapActivityLengths.vue";
import RecapPlatforms from "../components/Recap/RecapPlatforms.vue";
import GameName from "../components/Games/GameName.vue";
import { useRecaps } from "../composables/useRecaps";
import { useAuthenticatedUser } from "../composables/useAuthenticatedUser";

const route = useRoute();
const setTitle = usePageTitle();
const year = parseInt(route.params.year as string);
const userId = parseInt(route.params.id as string);

// released recaps are for everyone logged in, admins can see them before that
const released = ref<boolean>();
const available = ref<boolean>();
const releasedRecaps = useRecaps();
const { authenticatedUser, waitForAuthenticatedUser, isAdmin } =
  useAuthenticatedUser();
const needsLogin = ref(false);
const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;

const progress = ref(0);
const failed = ref(false);
const user = ref<User>();
const recap = ref<Recap>();

// plain strings for the cards
const gameNames = computed(
  () => new Map(recap.value?.games.map((g) => [g.game_id, g.name])),
);
const totals = computed(() => recap.value!.totals);
const prev = computed(() => recap.value!.previous_year);

const oldestGame = computed(() =>
  recap
    .value!.games.filter((g) => g.release_year)
    // most played first, and sort is stable, so ties go to the most played one
    .sort((a, b) => a.release_year! - b.release_year!)
    .at(0),
);

onMounted(async () => {
  setTitle(`${year} Recap`);
  await waitForAuthenticatedUser();
  if (!authenticatedUser.value) {
    needsLogin.value = true;
    return;
  }
  try {
    const recaps = await releasedRecaps.load();
    released.value = recaps.some((r) => r.year === year);
    available.value = released.value || isAdmin.value;
    if (!available.value) return;
    const [u, r] = await Promise.all([
      TimeplayedAPI.getUser(userId),
      loadRecap(userId, year, (p) => (progress.value = p)),
    ]);
    user.value = u;
    recap.value = r;
    setTitle(`${u.name} - ${year} Recap`);
  } catch (e) {
    console.error(e);
    failed.value = true;
  }
});
</script>

<template>
  <!-- container-xl, the global css breaks .container on small screens -->
  <div class="container-xl px-0 mt-4 mb-5">
    <LoginPrompt v-if="needsLogin" />
    <p v-else-if="available === false" class="text-center my-5">
      Recap not available
    </p>
    <p v-else-if="failed" class="text-center my-5">Couldn't load the recap</p>
    <LoadingBar v-else-if="!recap || !user" :percent="progress" />

    <template v-else>
      <header class="d-flex align-items-center gap-3 flex-wrap">
        <DiscordAvatar :user="user" :max-width="72" />
        <div>
          <div class="small text-body-secondary">{{ user.name }}</div>
          <h1 class="fw-bold mb-0">{{ year }} recap</h1>
        </div>
      </header>
      <div v-if="!released" class="alert alert-warning mt-3 mb-0">
        Not released yet, only admins can see it
      </div>

      <p v-if="!totals.sessions" class="text-body-secondary my-5">
        No activity in {{ year }}
      </p>

      <template v-else>
        <div class="row row-cols-2 row-cols-md-3 row-cols-lg-5 g-3 mt-2">
          <div class="col">
            <RecapStatTile
              label="Playtime"
              :value="formatDuration(totals.seconds)"
              :sub="`${formatDuration(totals.seconds / recap.days.length)} per day`"
              :change="percentChange(totals.seconds, prev?.seconds)"
              :previousYear="year - 1"
            />
          </div>
          <div class="col">
            <RecapStatTile
              label="Activities"
              :value="`${totals.sessions}`"
              :sub="`${formatDuration(totals.seconds / totals.sessions)} average`"
              :change="percentChange(totals.sessions, prev?.sessions)"
              :previousYear="year - 1"
            />
          </div>
          <div class="col">
            <RecapStatTile
              label="Games"
              :value="`${totals.games}`"
              :sub="`on ${recap.platforms.length} ${recap.platforms.length === 1 ? 'platform' : 'platforms'}`"
              :change="percentChange(totals.games, prev?.games)"
              :previousYear="year - 1"
            />
          </div>
          <div class="col">
            <RecapStatTile
              label="Days played"
              :value="`${totals.days_played}`"
              :sub="`of ${recap.days.length} (${((totals.days_played / recap.days.length) * 100).toFixed(0)}%)`"
            />
          </div>
          <div class="col" v-if="recap.community">
            <RecapStatTile
              label="Share of all playtime"
              :value="`${recap.community.share.toFixed(recap.community.share < 10 ? 1 : 0)}%`"
              :sub="`#${recap.community.rank} of ${recap.community.players} players`"
            />
          </div>
        </div>

        <section class="mt-5">
          <h2 class="h4 fw-bold mb-3">Games</h2>
          <RecapTopGames :games="recap.games" :showNew="!!prev" />
        </section>

        <section class="mt-5">
          <h2 class="h4 fw-bold mb-3">Release years</h2>
          <div class="row g-3 mb-3">
            <div class="col-12 col-md" v-if="oldestGame">
              <RecapStatTile
                label="Oldest game"
                :value="`${oldestGame.release_year}`"
              >
                <a
                  :href="`/game/${oldestGame.game_id}`"
                  class="link-body-emphasis text-decoration-none"
                  ><GameName :game="oldestGame"
                /></a>
                · {{ formatDuration(oldestGame.seconds) }}
              </RecapStatTile>
            </div>
            <div class="col-12 col-md">
              <RecapStatTile
                :label="`Released in ${year}`"
                :value="`${recap.games.filter((g) => g.release_year === year).length}`"
                :sub="`of ${totals.games} games played`"
              />
            </div>
            <!-- only makes sense when there's a year before to compare with -->
            <div class="col-12 col-md" v-if="prev">
              <RecapStatTile
                label="First time played"
                :value="`${totals.new_games}`"
                :sub="`of ${totals.games} games played`"
              />
            </div>
          </div>
          <RecapReleaseYears :games="recap.games" :year="year" />
        </section>

        <section class="mt-5">
          <h2 class="h4 fw-bold mb-3">Activity</h2>
          <RecapCalendar
            :days="recap.days"
            :daySessions="recap.daySessions"
            :year="year"
          />
          <div class="row g-3 mt-1">
            <div class="col-12 col-md-4" v-if="recap.longest_streak">
              <RecapStatTile
                label="Longest streak"
                :value="`${recap.longest_streak.days} days`"
                :sub="`${shortDate(recap.longest_streak.start)} – ${shortDate(recap.longest_streak.end)}`"
              />
            </div>
            <div class="col-12 col-md-4" v-if="recap.longest_break">
              <RecapStatTile
                label="Longest break"
                :value="`${recap.longest_break.days} days`"
                :sub="`${shortDate(recap.longest_break.start)} – ${shortDate(recap.longest_break.end)}`"
              />
            </div>
            <div class="col-12 col-md-4" v-if="recap.biggest_day">
              <RecapStatTile
                label="Most played day"
                :value="formatDuration(recap.biggest_day.seconds)"
                :sub="`${shortDate(recap.biggest_day.date)} · ${gameNames.get(recap.biggest_day.top_game_id)}`"
              />
            </div>
          </div>
        </section>

        <section class="mt-5">
          <h2 class="h4 fw-bold mb-3">Activity length</h2>
          <RecapActivityLengths :sessions="recap.activities" />
        </section>

        <section class="mt-5" v-if="recap.records">
          <h2 class="h4 fw-bold mb-3">Records</h2>
          <div class="row g-3">
            <div class="col-12 col-md-6 col-lg-4">
              <RecapStatTile
                label="Most regularly played"
                :value="gameNames.get(recap.records.most_regular.game_id)!"
                :sub="`Played in ${recap.records.most_regular.weeks} of ${recap.records.most_regular.of} weeks`"
              />
            </div>
            <div class="col-12 col-md-6 col-lg-4">
              <RecapStatTile
                label="Longest streak on one game"
                :value="`${recap.records.game_streak.days} days`"
                :sub="`${gameNames.get(recap.records.game_streak.game_id)} · ${shortDate(recap.records.game_streak.start)} – ${shortDate(recap.records.game_streak.end)}`"
              />
            </div>
            <div class="col-12 col-md-6 col-lg-4">
              <RecapStatTile
                label="Most played game in one day"
                :value="formatDuration(recap.records.biggest_game_day.seconds)"
                :sub="`${gameNames.get(recap.records.biggest_game_day.game_id)} · ${shortDate(recap.records.biggest_game_day.date)}`"
              />
            </div>
            <div class="col-12 col-md-6 col-lg-4">
              <RecapStatTile
                label="Most games in one day"
                :value="`${recap.records.most_games_day.games} games`"
                :sub="shortDate(recap.records.most_games_day.date)"
              />
            </div>
            <div class="col-12 col-md-6 col-lg-4">
              <RecapStatTile
                label="Busiest week"
                :value="formatDuration(recap.records.busiest_week.seconds)"
                :sub="`${shortDate(recap.records.busiest_week.start)} – ${shortDate(recap.records.busiest_week.end)}`"
              />
            </div>
            <div class="col-12 col-md-6 col-lg-4" v-if="recap.longest_session">
              <RecapStatTile
                label="Longest activity"
                :value="formatDuration(recap.longest_session.seconds)"
              >
                <a
                  :href="`/activity/${recap.longest_session.activity_id}`"
                  class="link-body-emphasis text-decoration-none"
                  >{{ gameNames.get(recap.longest_session.game_id) }}</a
                >
                · {{ shortDate(recap.longest_session.date) }}
              </RecapStatTile>
            </div>
          </div>
        </section>

        <section class="mt-5">
          <h2 class="h4 fw-bold mb-3">Months</h2>
          <div class="row g-3">
            <div class="col-12 col-lg-6">
              <RecapMonthStack
                title="By game"
                :daySessions="recap.daySessions"
                :year="year"
                :items="
                  recap.games.map((g) => ({ id: g.game_id, name: g.name }))
                "
                :keyOf="(a) => a.game_id"
              />
            </div>
            <div class="col-12 col-lg-6">
              <RecapMonthStack
                title="By platform"
                :daySessions="recap.daySessions"
                :year="year"
                :items="
                  recap.platforms.map((p) => ({
                    id: p.platform_id,
                    name: p.name,
                    color: p.color,
                  }))
                "
                :keyOf="(a) => a.platform_id"
              />
            </div>
          </div>
          <RecapMonths
            class="mt-3"
            :months="recap.months"
            :gameNames="gameNames"
          />
        </section>

        <section class="mt-5">
          <h2 class="h4 fw-bold mb-3">Time of day</h2>
          <p class="small text-body-secondary">Times in {{ timezone }}</p>
          <RecapTimeOfDay
            :weekdays="recap.weekdays"
            :hours="recap.hours"
            :weekHours="recap.weekHours"
          />
        </section>

        <section class="mt-5">
          <h2 class="h4 fw-bold mb-3">Platforms</h2>
          <RecapPlatforms :platforms="recap.platforms" />
        </section>
      </template>
    </template>
  </div>
</template>
