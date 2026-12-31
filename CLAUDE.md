Timeplayed is a service that tracks playtime. It originally only tracked through Discord (using [Oblivionis](https://github.com/Hamuko/oblivionis), now our own bot), but nowadays can also do it through an API.

# Rules

- Code should always be formatted (see Commands below)
- All tests should always pass
- Any new feature should have a test added if possible
- For every change, ask what happens to existing data and existing users (rows already in prod, stored permission arrays, API clients). New defaults only apply to new rows, so existing ones may need an evolution. Tests that only create fresh users won't catch this
- `docs/VISIBILITY.md` decides who can see what (guests, logged in, anonymous, private, quarantined, NSFW, pending and hidden). Read it before adding or changing any page or API route that shows users, games or activity, and update it when a rule changes
    - Rules marked 🚧 are decided but not built yet. Remove the mark when building one, and update what's said about it under Background
    - Where Background says something else, `docs/VISIBILITY.md` wins
- Never make any write requests to production without permission (reads are OK)
- Don't be cute. Timeplayed primary function is numbers and statistics. Think last.fm, but for playtime.
    - As an example, if you're making a "top played games" list, don't put in any "What kept you busy" paragraph. Just put a title (Top played games) and list the games!
- Avoid custom CSS as much as possible. We don't want to maintain that. Just use plain HTML or Bootstrap or whatever framework we use has to offer.
- The site is primarily developed for desktop usage. However, it should still be browsable and have no layout issues on mobile.
    - Especially the manual tracking page has to work well on mobile, as that is where it will most likely be used
- Site should be 100% compatible and look correct on Chromium based browsers, Safari (WebKit) and Firefox
    - Safari is particularly important on mobile
- In general, try to show as much info as possible, if it makes sense:
    - On mobile (small screens) remove less important stuff
- Avoid special cases as much as possible: the same thing should look and work the same everywhere (eg, the rows of an activity list are the same on every page, also on the game's own page)
- Always prefer readable, maintainable code over fancy code
    - Python ternaries (`x if cond else y`) are OK when both values are simple and the condition is short, so it reads like a sentence: `state = "hidden" if game.get_hidden() else "visible"`
    - Otherwise use a normal `if` block, e.g. when the values are real expressions (`parts[1].strip().lower() if len(parts) > 1 else ""`), ternaries are chained, or the ternary is inside an f-string or function call
    - JS/TS ternaries (`a ? b : c`) are fine
- API routes should be intuitive and easy to use from code: a plain resource route returns JSON of what's there, and sub-resources get their own path instead of query flags
    - Example: `GET /game/{id}/cover` lists the cover's source, credits and versions; `GET /game/{id}/cover/{version}` redirects to that image, so it can go straight into an `<img src>`

# Git rules/workflow

- Never commit database backups (`storage_v2_*.sql`) or `backend/docker-compose.yml` (it holds the Discord token). Both are gitignored, keep it that way.
- Never push, tag or make releases (`make release`, `make-release.sh`). The user does that
- Commit messages start with the area, then what was done: `frontend: show child platforms on the platform page`, `backend: ...`, `e2e: ...`
- You may commit when all of these hold:
    - Formatting passes and all tests pass
    - The change does exactly what was asked, nothing more
    - It involved no judgment calls the user hasn't seen (design choices, behavior changes, schema changes, anything you'd want to ask about)
    - Otherwise only stage the edits and ask the user for approval
- The user commits between turns sometimes. Check `git status` and `git log` before resetting, switching branches or amending.
- When a task needs several commits, work in chunks: finish one chunk (a fix plus its small follow-ups, or one feature end to end), format and test it, stage exactly its files with `git add`, then commit it or stop for review, per the rule above. Don't build everything first and suggest a split afterwards, and don't stop after every one-line change either.
- When the user asks for a tweak to a commit that was just made and isn't pushed, amend it instead of adding a "fix" commit.

# Workflow

- Keep `NOTES.md` at the repo root up to date, so several agents (some with small context windows) can hand work over to each other. It's gitignored, don't commit it.
    - Read it before starting work. Create it if it's missing
    - Update it whenever you finish a chunk, make a decision, or stop partway
    - Always rewrite the whole file, never append to it. It has exactly these sections, each once, in this order:
        - `## Current task`: what is being worked on, and what's done so far
        - `## Decisions`: decisions for the current task, and why
        - `## Next`: the next steps
        - `## Gotchas`: surprises found along the way that the next agent should know
    - Don't track what git already knows (uncommitted files, recent commits). Run `git status` and `git log` instead
    - Keep it short and current: point to files (`path:line`) instead of pasting code, and remove things that are finished and committed. Anything that stays true for the whole project belongs in this file instead
    - Never write secrets (tokens, `backend/docker-compose.yml` contents) or prod user data in it

# Layout

- `backend/`: Python, FastAPI + peewee + PostgreSQL, plus the Discord bot. See `backend/README.md` for env variables, evolutions and restoring backups.
    - `tpbackend/main.py`: starts everything (API, Discord bot)
    - `tpbackend/storage.py`: the database models
    - `tpbackend/operations.py`: shared logic. `add_session` is the single path for creating activities (API, live tracking, Discord), with overlap checks
    - `tpbackend/common/stats_query.py`: the shared base of the game, platform and user stats queries (totals, counts, children counted in their parent)
    - `tpbackend/api/`: public API routes. `tpbackend/admin/`: admin API routes (hidden from Swagger)
    - `tpbackend/discord/`: the bot. `presence.py` tracks what users play, `sessions.py` stores finished sessions
    - `evolutions/<n>.sql`: database migrations, applied in order at startup. To change the schema add the next number; never edit one that has been released (run in prod). Ones that aren't released yet can be edited or squashed, then restore a backup into the dev environment (see Commands) so they're applied again from the released state
    - `e2e/`: e2e tests against the API in docker
    - Images (covers) are kept in S3 (`tpbackend/files/storage.py`, the `S3_*` env variables are required, they say where new files go). Each object is an `s3_file` row (key, content type, size, checksum) in an `s3_bucket` (endpoint, region, name), `File` subclasses like `ImageFile` point to it, so never assume the current bucket for stored files. Browsers load them straight from the public bucket, at `<endpoint>/<bucket name>/<key>`. e2e runs SeaweedFS as the bucket
- `frontend/`: Vue 3 + TypeScript + Bootstrap 5 (+ Bootstrap Icons), built with Vite
    - `src/views/`: one component per page, routes in `src/router/index.ts`
    - `src/components/`: shared components, grouped by area (Games, Users, Admin, Recap...). Games and platforms share the ones in `Lists/`, a `kind` prop tells them apart
    - `src/api.client.ts` / `src/admin.client.ts`: API clients. `src/api.schema.d.ts` is generated from the backend's OpenAPI, don't edit it by hand

# Commands

Python lives in `.venv` at the repo root. direnv sets it up (`.envrc`); without direnv, run `export PATH="$PWD/.venv/bin:$PATH"` from the repo root first.

- Repo root: `make format` formats both backend and frontend
- `backend/`:
    - `make format` / `make format-check` (black)
    - `make test`: unit tests (`tpbackend/**/*_test.py`), no dependencies
    - `make e2e`: e2e tests, needs docker. `make e2e-up`, `pytest e2e`, `make e2e-down` to iterate
        - Docker Desktop on macOS hides file ownership, so anything shared on disk between the e2e containers and the tests can pass locally and fail on Linux in CI. Prefer sharing through the database
    - `make dev`: the dev environment (formats, runs unit tests, builds the image, `docker compose up -d` with `backend/docker-compose.yml`, follows the logs). Postgres data is in `backend/psql_volume`
        - Since it never exits, agents run it as a background task. It needs the venv on PATH (`black`), so without direnv: `PATH="$PWD/../.venv/bin:$PATH" make dev` from `backend/`
        - It's up within seconds. Check the log for "Database is up to date" instead of writing wait loops
        - The dev environment is disposable: do whatever you need in it (reset data, run write requests, apply evolutions). A prod backup restores it (below)
    - Restoring a prod backup into the dev environment (`backend/storage_v2_*.sql`, newest by date in the name), with the dev compose down:
        1. `docker compose up -d postgres --wait`, copy the backup into the container with `docker cp`
        2. In the container, as `$POSTGRES_USER`: `DROP DATABASE IF EXISTS storage_v2 WITH (FORCE)`, `CREATE DATABASE storage_v2 OWNER "$POSTGRES_USER"`, then `psql -d storage_v2 -f <backup>`
        3. `docker compose down`. The next `make dev` applies the newer evolutions
- `frontend/`:
    - `npm run format` / `npm run format-check` (prettier)
    - `npm run build`: type checks and builds
    - `npm run generate-schema`: regenerates `src/api.schema.d.ts` after API changes (needs the backend running on localhost:8000). Or against the e2e backend, after `make e2e-up`: `npx openapi-typescript http://localhost:58000/openapi.json -o src/api.schema.d.ts`, then `npm run format`

CI runs format-check, `make test`, `make e2e` and `npm run build`. If those pass locally, CI passes.

# Background

- The website is the interface for everything. Don't add Discord commands: only `!help`, `!token` (how users get the token they log in with on the website) and `!revoke_tokens` are left. The `AdminCommand` base class is kept on purpose for later, even though nothing uses it.
- The bot never posts in the Discord server's channels; they stay completely silent. All of its communication is through DMs with a single user. Never add code that sends anything to a channel (announcements, notifications, error reports, replies), not even behind a flag. Two exceptions: the admin channel (`DISCORD_ADMIN_CHANNEL`) and when someone posts one of the bot's commands in a channel by mistake, it reacts with 👀 and DMs them (`channel_receive` in `backend/tpbackend/discord/bot.py`).
- `/admin` on the website is the only admin tool. Its most used part is the Covers tab, mostly used on a phone. IGDB ID 0 means "not on IGDB".
- User permissions are abuse switches, added after real misuse, so check them in the backend on every path, not just in the frontend:
    - `commands`: the remaining Discord commands
    - `add_playtime`: adding time already played (manual tracking, API), the easiest one to abuse
    - `live_playtime`: starting and stopping live sessions (manual tracking, API). Without it a running session isn't counted as playing now and can only be aborted
    - `edit_activity`: changing an activity's game or platform, also moving PC activity in settings
    - Deleting your own activity, making it shorter, seeing or aborting your own live session and searching IGDB need no permission
    - `discord_tracking`: whether the user's Discord playtime is tracked
- Users are only known by their Discord username, display names aren't stored or shown (only in the Discord ID lookup in `/admin`)
- Logged out, the site never says who played what, or when. Every new page and API route has to follow it. Existing clients without a token get a 401 (`require_login` in `user/utils.py`, or `AuthenticatedUser` on the route)
    - Never when logged out: any activity (`/activities`, `/activity/*`), a user combined with a game, platform or `before`/`after` on any route (also the lists: `/games-stats?user=`, `/users-stats?game=`), a user's playtime per day (the heatmap, `/charts/playtime/by_day?user=`), what they're playing now, a user's `last_activity` (also not as lastmod in the sitemap), recaps
    - Public: a user's name and all time totals
    - Pages, logged out:
        - User page: name and stats
        - Game page: name and stats, heatmap, breakdown, top platforms (all time), graphs
        - Platform page: name and stats, heatmap, breakdown, top games (all time), graphs
        - User list, Players on Browse: names and all time playtime
        - Activity pages, recaps and a user's full lists (`/user/<id>/games` etc): `LoginPrompt.vue`
- Privacy settings are user permissions too, set in settings, all off by default. None of them affect recording (activity, history, Discord history) or the admin routes, which show everything:
    - `anonymous`: "User <id>", Discord default avatar, no `discord_id` in the public API. Admins can set `hide_avatar` (only the default avatar), the user can't turn it off
    - `private`: left out of everything public (lists, totals, user counts, charts, game/platform stats, now playing, sitemap), even for themselves. Routes filtered to one user (`/user/{id}`, `?user=`) allow only that user and 404 for others (`check_user_filter` in `user/utils.py`, `visible_activity()` in `activity/visibility.py`). New public routes need the same filtering
    - `quarantined` (set by admins, not a setting): private, and they only see themselves. Everyone's lists, totals and charts have only their own activity, other users are a 404. `visible_users()` in `activity/visibility.py` and `User.is_private_to` decide it from the viewer, so every public route needs to pass it
- Now playing is a number for everyone (`/playing`, the stats card). Logged in, a user's page also shows what they're playing, first in their activity card (`/user/{id}/playing`, `PlayingNowRows.vue`), NSFW games only to themselves and hidden games never. Users see their own running sessions, manual and Discord, in the banner under the navbar (`PlayingBanner.vue`). Only `/admin` lists everyone who's playing
- Activities have no length limit. Admins hide the ones that look wrong by hand (eye button in /admin, Activities, sort by duration). Hidden activity (also of hidden games, like overlays) is counted nowhere, not even for its user, but they see it in their own activity list (`include_hidden` on `/activities`, marked with an eye) and on its activity page
- Public routes only let users change their own activity. Admins edit other users' through the admin routes.
- Pages are either about everyone or about one user, never switchable. `/stats`, Browse, the lists (`/games`, `/platforms`, `/users`) and game and platform pages are always about everyone. One user's numbers are on their profile, and in full on `/user/<id>/activities`, `/games` and `/platforms` (`UserSubPage.vue`, logged in only). Private users see everyone's numbers without their own, quarantined users only their own, a notice on their own profile says why
- The front page (`/`) is only for visitors: what the site is, next to everyone's most played games of all time (`VisitorIntro.vue`). Logged in it redirects to your own profile, so nobody mistakes everyone's numbers for their own. The logo and the first navbar link ("Profile", "Home" when logged out) go straight to the profile, which also announces new recaps (`RecapAnnouncement.vue`)
- Admins see how many games there are to review in a banner under the navbar, on every page but `/admin` (`AdminReviewBanner.vue`)
- Trending on Browse is how you see what others are playing, without saying who: the games with the biggest rise in players the last 30 days, at least 2 players (`tpbackend/charts/games.py`). Not shown while searching
- Recently played on Browse, next to Trending, shows that the site is alive: the games someone played last and how long ago (`RecentGamesList.vue`). Never who, playtime or player counts. Not shown while searching
- Activity lists are always about one user: other people's activities are only on their user pages. The short ones (`RecentActivityCard.vue` on the profile, a day in the heatmap) share `ActivityRow.vue`. The full list is a table to sort and filter (`ActivityTable.vue`), its sort and filters are only in the url. Game and platform pages have no activity list, but a "Your stats" card (`YourStatsCard.vue`, blue, with your avatar, your own heatmap) when you've played it, linking to your activities there (`/user/<id>/activities?game=` or `?platform=`). No feed of everyone's activity
- NSFW games (flagged, or a child of one) only exist for logged in users who have played them, each sees only their own playtime and "1 player". For everyone else they're left out of all lists, stats and the player's public totals. The exception is asking for an exact ID when logged in (`/game/{id}`, `/games/{ids}`, covers): manual tracking needs it for a game you haven't played yet. Admin routes show everything. Games added through IGDB that it calls erotic are flagged automatically, admins double-check them with the NSFW filter in `/admin`, Games
- `activity/visibility.py` decides who sees which activity and games (private users, NSFW). Every public query goes through it (`ActivityQuery.visible_to`, `GameQuery.visible_to`, the `viewer` of the `*StatsQuery.base` functions), new ones have to as well
- The backend is one process, but sync routes run in a thread pool, so shared things (like the IGDB client) must be thread-safe. For "only do this once" work (like fetching a cover), use `KeyedLock` (`tpbackend/keyed_lock.py`): a unique constraint alone still lets every request do the work before one insert wins
- Activity data from 2025 is messy: manual backfills with hand-typed timestamps and duplicates. Overlap detection only exists since 2025-12-21. Odd rows from that time are usually manual entries, not bugs.
