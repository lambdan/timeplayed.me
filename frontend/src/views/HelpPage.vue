<script lang="ts" setup></script>

<template>
  <div style="max-width: 900px; margin: auto">
    <h1 class="mb-3">Help</h1>

    <ul>
      <li>
        <a href="#import">Can I import/backfill my played time?</a>
      </li>
      <li>
        <a href="#session-limit">What are the rules for tracked time?</a>
      </li>
      <li>
        <a href="#automatic-tracking">Automatic tracking</a>
        <ul>
          <li>
            <a href="#what-is-tracked">What is automatically tracked?</a>
          </li>
          <li>
            <a href="#consoles">Can I track games played on consoles?</a>
          </li>
          <li>
            <a href="#playstation-8-hours"
              >Why do my PlayStation sessions stop at 8 hours?</a
            >
          </li>
          <li>
            <a href="#game-not-showing"
              >I played a game, but it doesn't show up?</a
            >
          </li>
          <li>
            <a href="#rename-game"
              >My game shows up as <code>game.exe</code>. Can I rename it?</a
            >
          </li>
          <li>
            <a href="#reduce-duration"
              >I left a game running. Can I reduce the duration?</a
            >
          </li>
          <li>
            <a href="#ignore-game"
              >How can I ignore a game I don't want to track?</a
            >
          </li>
        </ul>
      </li>
      <li>
        <a href="#settings">Settings</a>
        <ul>
          <li>
            <a href="#pc-platform"
              >How do I specify Windows, Mac or Linux for my PC activity?</a
            >
          </li>
        </ul>
      </li>
      <li>
        <a href="#api-section">API</a>
      </li>
    </ul>

    <hr />

    <h2 id="import">Can I import/backfill my played time?</h2>
    <p>No. All you can do is wish you found this site earlier.</p>

    <h2 id="session-limit">What are the rules for tracked time?</h2>
    <p>To keep the stats fair and realistic, some rules are in place:</p>
    <ul>
      <li>
        You can't manually add time that overlaps two other games
        <ul>
          <li>In other words: you can only play two games at once</li>
        </ul>
      </li>
      <li>Overlapping activities of the same game and platform are merged</li>
      <li>
        An admin may "quarantine" you if your stats don't seem plausible,
        meaning nobody else can see your stats, and you only see your own
      </li>
    </ul>

    <h2 id="automatic-tracking">Automatic tracking</h2>

    <h5 id="what-is-tracked" class="mt-4">What is automatically tracked?</h5>
    <p>
      Basically, if you can see on your Discord profile that you are playing
      something, it will be tracked:
    </p>
    <div class="row">
      <div class="col-lg-6">
        <img src="/images/playing_profile.png" class="img-fluid mb-2" />
        <p>Or in the user list:</p>
        <img src="/images/playing_list.png" class="img-fluid mb-3" />
      </div>
    </div>
    <p>Once you stop playing, the bot will notice and send the duration in.</p>

    <h5 id="consoles" class="mt-4">Can I track games played on consoles?</h5>
    <p>
      Consoles that can show your activity in Discord, such as PlayStation and
      Xbox, are tracked automatically. For this to work, your PlayStation
      Network or Xbox Live account needs to be connected to Discord, with it
      displayed as your status. You can do that in Discord under User Settings →
      Connections:
    </p>
    <div class="row">
      <div class="col-lg-6">
        <img src="/images/psn_connection.png" class="img-fluid mb-3" />
      </div>
    </div>
    <p>
      Other consoles can be tracked on the
      <a href="/manual-tracking">manual tracking page</a>.
    </p>

    <h5 id="playstation-8-hours" class="mt-4">
      Why do my PlayStation sessions stop at 8 hours?
    </h5>
    <p>
      PlayStation's Discord integration seems to end a session after exactly 8
      hours, even if you keep playing. The 8 hours are stored, but anything
      after that isn't tracked. It's recommended you either stop before 8 hours,
      or add the time after that on the
      <a href="/manual-tracking">manual tracking page</a>.
    </p>

    <h5 id="game-not-showing" class="mt-4">
      I played a game, but it doesn't show up?
    </h5>
    <ul>
      <li>Sessions shorter than 30 seconds are discarded.</li>
      <li>
        Ensure you have activity sharing enabled on Discord. If you have a game
        running, and you can't see it under your name in the server's user list,
        the bot can't see it either (see above).
      </li>
      <li>
        If it works for other games, it is possible your game is doing something
        weird with its activity duration. For example, Mass Effect Legendary
        Edition will start a new session (resetting the playtime) when you quit
        out to the launcher.
      </li>
    </ul>

    <h5 id="rename-game" class="mt-4">
      I added a game manually to Discord, but it's showing up as
      <code>game.exe</code>. Can I rename it so it automatically gets properly
      named here?
    </h5>
    <p>
      If you go into the Registered Games section in Discord settings, you can
      click a <strong>non-verified</strong> game's title to rename it to
      whatever you want.
    </p>
    <p>
      To change the game of an activity that's already saved, open the activity
      and click the <i class="bi bi-pencil"></i> next to its game.
    </p>

    <h5 id="reduce-duration" class="mt-4">
      I left a game running. Can I reduce the duration?
    </h5>
    <p>
      Yes, open the activity and click the <i class="bi bi-pencil"></i> next to
      its duration. It can only be made shorter, not longer.
    </p>

    <h5 id="ignore-game" class="mt-4">
      I don't want to track a particular game I am playing. How can I ignore it?
    </h5>
    <p>
      Go into the Registered Games section of Discord and click the eye to
      toggle detection. (Note that this hides the game from all of Discord).
    </p>
    <p>
      Alternatively you can delete the session afterwards: open the activity and
      click the <i class="bi bi-trash"></i> next to its title.
    </p>

    <hr />

    <h2 id="settings">Settings</h2>

    <h5 id="pc-platform" class="mt-4">
      How do I specify Windows, Mac or Linux for my PC activity?
    </h5>
    <p>
      Set your PC operating system on the
      <a href="/settings">settings page</a>.
    </p>
    <p>
      To change the platform of an activity that's already saved, open the
      activity and click the <i class="bi bi-pencil"></i> next to its platform.
    </p>

    <hr />

    <h2 id="api-section">API</h2>

    <p>
      With the public API you can build your own playtime tracking and get your
      data out. See the <a href="/api/docs">Swagger page</a>.
    </p>
    <p id="api-token">
      To authenticate you need a token. You can get one by sending
      <code>!token</code> to the bot in a DM.
    </p>
    <p>To get started, here are some example scripts for Linux:</p>
    <ul>
      <li>
        <a
          href="https://gist.github.com/lambdan/440b5dd4a6fb264716234b153fe6073b"
          >tp.bash</a
        >
      </li>
      <li>
        <a
          href="https://gist.github.com/lambdan/4639e3a451b94b6e38ae1e31f99f7838"
          >tp.steam.bash</a
        >
      </li>
    </ul>
  </div>
</template>
