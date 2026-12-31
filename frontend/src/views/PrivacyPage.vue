<template>
  <div class="mx-auto" style="max-width: 840px">
    <h1 class="mb-3">Privacy</h1>
    <p>
      Timeplayed is meant to track you, but it is
      <a href="https://github.com/lambdan/timeplayed.me">open source</a>, so you
      can check exactly what is tracked. In short:
    </p>
    <ul>
      <li>
        <strong>Stored:</strong> your Discord ID, name and avatar, everything
        you play, changes you make on the site and when you were last active
      </li>
      <li>
        <strong>Deleted after 30 days:</strong> your Discord presence log and
        DMs with the bot
      </li>
      <li>
        <strong>Everyone can see:</strong> your name, avatar, Discord ID and
        total stats, but not what you played or when
      </li>
      <li>
        <strong>Logged in can see:</strong> what you played and when, and what
        you're playing right now
      </li>
      <li><strong>Admins can see:</strong> everything</li>
      <li>
        <strong>Hiding it:</strong> make yourself anonymous or private in
        <RouterLink to="/settings">Settings</RouterLink>
      </li>
      <li><strong>Removing it:</strong> contact an admin</li>
    </ul>
    <p>
      No cookies, analytics or ads. Avatars and covers are loaded from other
      sites, like Discord. Your IP address shows up in the server logs, which
      are rotated automatically.
    </p>
  </div>
</template>
