# Visibility

Who can see what on Timeplayed. The model is last.fm: an activity here is like a scrobble there.

Rules marked 🚧 are decided but not built yet.

# Principles

- **Guests never see what an individual user played, or when.** A boss shouldn't be able to find out that someone who called in sick played games that day.
- **Logged in users are part of the community.** They can see what others play, perhaps to find new friends to play with.
- **NSFW (adult) games are only visible to the people who played them.**
- **Admins see everything**, but only in the admin UI. On the rest of the site they are like any other user.
    - Game aliases are only shown there
- **The API follows the same rules as the site.** Hiding something only in the frontend is not enough.

# What you can see

This is for regular users. [User types](#user-types) has the exceptions.

| | Guests | Logged in |
| --- | --- | --- |
| **Whole site** | | |
| Browse, sitewide stats, lists of games, platforms and users | ✅ | ✅ |
| Number of users playing right now | ✅ | ✅ |
| **Game and platform pages** | | |
| Total stats, heatmap, breakdown, charts | ✅ | ✅ |
| Top platforms (game page), top games (platform page) | All time only | ✅ |
| Top players | ❌ | ✅ |
| Your own stats | ❌ | ✅ |
| **User pages** | | |
| Name, avatar, all time stats, when they first played | ✅ | ✅ |
| Heatmap, or any other playtime per day | ❌ | ✅ |
| When they last played | ❌ | ✅ |
| Playing now | ❌ | ✅ |
| Activities | ❌ | ✅ |
| Top games, top platforms, charts | ❌ | ✅ |
| Recaps | ❌ | ✅ |

- **Playing now** is shown on a user's page while they are playing something. Others don't see it if the game is NSFW. Hidden games (like overlays) are never shown, not even to the user themselves. A game that's already in the database is shown like anywhere else.
    - A new game that isn't in the database yet is shown with the raw name from Discord, to show that we're aware of it. Logged in users can see that name in Discord anyway. It's added when the session ends, and is then pending like any other

# User types

None of these affect what is recorded. Anonymous and private are settings, off by default.

| | Their stats are visible to | They can see |
| --- | --- | --- |
| Regular (default) | Everyone, as in the table above | Everything in the table above |
| Anonymous | Same as regular, but without their identity | Same as regular |
| Private | Only themselves | Same as regular |
| Quarantined | Only themselves | The whole site, but only with their own stats |

## Anonymous

- Set by the user
- Shown as "User \<id\>" with a generic avatar. Their Discord ID is hidden too
- Admins can also hide only a user's avatar, the user can't turn that off

## Private

- Set by the user
- Not shown anywhere and not counted in any stats, neither for guests nor logged in users
- They see their own stats on their profile, but everyone's stats don't include them, not even when they look themselves
- Games they add are added like any other, and show up for other users

## Quarantined

- Set by an admin, usually because of unrealistic stats. It's a sort of punishment
- Like private, nobody else can see them or their stats
- They can visit all pages as usual, but everyone else's stats are left out. Games and platforms they haven't played themselves just look empty
- Other users don't exist for them: their pages are a 404, and they're left out of all lists
- They can still log out and browse as a guest

# NSFW games

- A game is NSFW if it's flagged, or if its parent is. Games added from IGDB that it calls erotic are flagged automatically
- Left out of all lists and stats, except for those who played them
- Each player only sees their own numbers, even if several people played the game
- Marked as NSFW where they are shown
- Exception: logged in users can open one by its exact ID, since manual tracking needs it for games they haven't played yet

# Pending games

- Games tracked through Discord start as pending, until an admin approves them. Anyone can fake a game in Discord (it's trivially easy), and its name could be anything
- Games added from IGDB are approved instantly, we trust IGDB's curation for now. So are games added by admins
- Shown as `<pending game>`, without cover. Users playing them (or has played them) see the original title.
- Only the identity is hidden: they are in lists, and their playtime counts in stats like any other game's
- A game is also approved if its parent is (DLCs, demos etc)

# Hidden activities

- Set by an admin, for one activity or a whole game
- Not included in any stats, not even the owner's
- Only the owner can see them (marked with an eye icon), and they can manage them as usual
