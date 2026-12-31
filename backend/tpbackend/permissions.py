from enum import StrEnum


class Permission(StrEnum):
    """stored as the plain string in user.permissions"""

    ADD_PLAYTIME = "add_playtime"
    ADMIN = "admin"
    ANONYMOUS = "anonymous"
    COMMANDS = "commands"
    DEVELOPER = "developer"
    DISCORD_TRACKING = "discord_tracking"
    EDIT_ACTIVITY = "edit_activity"
    HIDE_AVATAR = "hide_avatar"
    LIVE_PLAYTIME = "live_playtime"
    PRIVATE = "private"
    QUARANTINED = "quarantined"


DESCRIPTIONS: dict[Permission, str] = {
    Permission.ADD_PLAYTIME: "Can add time already played (manual tracking page, API)",
    Permission.ADMIN: "Can use admin commands in Discord and the admin page",
    Permission.ANONYMOUS: "Name, avatar and Discord ID are hidden on the site ('User <id>')",
    Permission.COMMANDS: "Can use Discord bot commands",
    Permission.DEVELOPER: "Can use the bot when it runs in dev mode (commands starting with .)",
    Permission.DISCORD_TRACKING: "Discord playtime is tracked",
    Permission.EDIT_ACTIVITY: "Can change the game or platform of their activity (activity page, settings, API)",
    Permission.HIDE_AVATAR: "Discord avatar replaced with the default one (offensive avatars etc)",
    Permission.LIVE_PLAYTIME: "Can start and stop live sessions (manual tracking page, API). Removing it discards their running session",
    Permission.PRIVATE: "Left out of everything public, only the user sees their own user page",
    Permission.QUARANTINED: "Left out of everything public like private, and only sees their own stats, other users don't exist for them (bogus stats etc)",
}

# new users get these
DEFAULT_PERMISSIONS = [
    Permission.COMMANDS,
    Permission.ADD_PLAYTIME,
    Permission.LIVE_PLAYTIME,
    Permission.EDIT_ACTIVITY,
    Permission.DISCORD_TRACKING,
]

ALL_PERMISSIONS = list(Permission)

# the user sets these on the settings page, admins set the rest
USER_SETTINGS = [
    Permission.ANONYMOUS,
    Permission.PRIVATE,
]
