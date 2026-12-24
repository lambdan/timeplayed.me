from enum import StrEnum


class Permission(StrEnum):
    """stored as the plain string in user.permissions"""

    ADMIN = "admin"
    ANONYMOUS = "anonymous"
    COMMANDS = "commands"
    DEVELOPER = "developer"
    DISCORD_TRACKING = "discord_tracking"
    FORCE_USERNAME = "force_username"
    HIDE_AVATAR = "hide_avatar"
    HIDE_PLAYING = "hide_playing"
    LONG_SESSIONS = "long_sessions"
    MANUAL_ACTIVITY = "manual_activity"
    PRIVATE = "private"
    QUARANTINED = "quarantined"
    SHOW_NSFW = "show_nsfw"


DESCRIPTIONS: dict[Permission, str] = {
    Permission.ADMIN: "Can use admin commands in Discord and the admin page",
    Permission.ANONYMOUS: "Name, avatar and Discord ID are hidden on the site ('User <id>')",
    Permission.COMMANDS: "Can use Discord bot commands",
    Permission.DEVELOPER: "Can use the bot when it runs in dev mode (commands starting with .)",
    Permission.DISCORD_TRACKING: "Discord playtime is tracked (Oblivionis sync, now playing)",
    Permission.FORCE_USERNAME: "Shown by username instead of Discord display name (offensive display names etc)",
    Permission.HIDE_AVATAR: "Discord avatar replaced with the default one (offensive avatars etc)",
    Permission.HIDE_PLAYING: "Left out of now playing",
    Permission.LONG_SESSIONS: "Activities can be longer than 16 hours, manually added ones too",
    Permission.MANUAL_ACTIVITY: "Can add activity and change its game or platform (manual tracking page, activity page, API)",
    Permission.PRIVATE: "Left out of everything public, only the user sees their own user page",
    Permission.QUARANTINED: "Left out of everything public like private, apart from the user's own private setting (bogus stats etc)",
    Permission.SHOW_NSFW: "Sees NSFW game titles and covers on the site (otherwise censored)",
}

# new users get these
DEFAULT_PERMISSIONS = [
    Permission.COMMANDS,
    Permission.MANUAL_ACTIVITY,
    Permission.DISCORD_TRACKING,
]

ALL_PERMISSIONS = list(Permission)

# the user sets these on the settings page, admins set the rest
USER_SETTINGS = [
    Permission.ANONYMOUS,
    Permission.HIDE_PLAYING,
    Permission.PRIVATE,
    Permission.SHOW_NSFW,
]
