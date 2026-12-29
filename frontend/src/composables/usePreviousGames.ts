import { computed, ref } from "vue";
import { readStorage, writeStorage } from "../utils.storage";

const LAST_GAME_KEY = "mt-last-game";
const LAST_PLATFORM_KEY = "mt-last-platform";
const PREVIOUS_GAMES_KEY = "mt-previousGames";
const MAX_PREVIOUS_GAMES = 10;

export interface PreviousGame {
  gameId: number;
  platformId: number;
  date: number;
}

function readPreviousGames(): PreviousGame[] {
  try {
    const parsed = JSON.parse(readStorage(PREVIOUS_GAMES_KEY) ?? "[]");
    return Array.isArray(parsed)
      ? parsed.filter((pg) => pg.gameId && pg.platformId)
      : [];
  } catch {
    return [];
  }
}

// shared by everything on the page
const stored = ref<PreviousGame[]>(readPreviousGames());
const previousGames = computed(() =>
  [...stored.value].sort((a, b) => b.date - a.date),
);

function store(games: PreviousGame[]) {
  stored.value = games;
  writeStorage(PREVIOUS_GAMES_KEY, JSON.stringify(games));
}

function forgetPreviousGame(gameId: number) {
  store(stored.value.filter((pg) => pg.gameId !== gameId));
}

/** preselected next time, and in previous games */
function rememberGame(gameId: number, platformId: number) {
  writeStorage(LAST_GAME_KEY, gameId.toString());
  writeStorage(LAST_PLATFORM_KEY, platformId.toString());
  const others = previousGames.value.filter(
    (pg) => pg.gameId !== gameId || pg.platformId !== platformId,
  );
  store(
    [{ gameId, platformId, date: Date.now() }, ...others].slice(
      0,
      MAX_PREVIOUS_GAMES,
    ),
  );
}

function lastGameId(): number | undefined {
  return Number(readStorage(LAST_GAME_KEY)) || undefined;
}

function lastPlatformId(): number | undefined {
  return Number(readStorage(LAST_PLATFORM_KEY)) || undefined;
}

/** the games tracked manually in this browser, most recent first */
export function usePreviousGames() {
  return {
    previousGames,
    forgetPreviousGame,
    rememberGame,
    lastGameId,
    lastPlatformId,
  };
}
