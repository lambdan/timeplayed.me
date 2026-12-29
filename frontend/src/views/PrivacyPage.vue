<script lang="ts" setup></script>

<template>
  <div style="max-width: 900px; margin: auto">
    <h1 class="mb-3">Privacy</h1>

    <p>
      Timeplayed is meant to track your playtime, so it's not a great site for
      privacy. That said, this is a hobby project, I don't want to be creepy,
      and it's entirely
      <a href="https://github.com/lambdan/timeplayed.me">open source</a>, so you
      can check exactly what is tracked. In short:
    </p>

    <h4 class="mt-4">What is stored</h4>
    <p>
      Your playtime: the game, platform and start and end time of every
      activity, from Discord, manual tracking or the API. It's kept permanently
      (that's the entire point!).
    </p>

    <h5>From Discord</h5>
    <ul>
      <li>Your Discord ID, to tie your user here to your Discord account.</li>
      <li>Your username and display name, so you're not just a number.</li>
      <li>Your avatar, so you get something nicer than the default one.</li>
      <li>Presence updates: every game you play is (hopefully) logged.</li>
      <li>
        Every DM you send the bot and its replies (minus the generated tokens).
      </li>
    </ul>
    <p>
      The presence log and DMs are deleted after 30 days. They're kept that long
      to help with debugging and spotting problematic games.
    </p>

    <h5>From the website</h5>
    <ul>
      <li>Setting changes (like changing setting x to y).</li>
      <li>Activity changes (like changing x seconds to y seconds).</li>
    </ul>
    <p>These are kept permanently, to detect abuse and fake stats.</p>

    <h4 class="mt-4">Who can see it</h4>
    <ul>
      <li>Admins can see everything.</li>
      <li>
        Everyone can see your name, your total playtime and how much you played
        each day, but not what you played.
      </li>
      <li>
        Logged in users can also see what you played and when: your activity,
        games, platforms and recaps.
      </li>
      <li>
        You can hide your name, or everything, in
        <RouterLink to="/settings">Settings</RouterLink>.
      </li>
      <li>
        NSFW games are only visible to those who have played them, and each only
        sees their own playtime.
      </li>
    </ul>

    <h4 class="mt-4">Cookies and storage</h4>
    <ul>
      <li>
        No cookies, analytics, ads or third parties. The exception is your
        avatar, which is loaded from Discord. Who knows what they do with that.
      </li>
      <li>Your browser's local storage keeps your settings and login token.</li>
      <li>
        Your IP address shows up in the server logs, which are rotated and
        deleted automatically.
      </li>
    </ul>

    <h4 class="mt-4">Removing your data</h4>
    <ul>
      <li>
        There will be a button for this eventually. Until then, contact an admin
        on the Discord server.
      </li>
      <li>
        Or make yourself private and leave the Discord server. That stops the
        tracking and hides your data from everyone except admins.
      </li>
    </ul>
  </div>
</template>
