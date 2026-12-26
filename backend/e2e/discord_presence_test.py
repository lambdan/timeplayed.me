import datetime

from tpbackend.discord import presence
from tpbackend.discord.presence import Playing
from tpbackend.permissions import Permission
from tpbackend.storage import Activity, DiscordHistory, DiscordPresence, Game, User

T0 = datetime.datetime(2026, 11, 22, 12, 0, tzinfo=datetime.UTC)


def minutes(n: float) -> datetime.timedelta:
    return datetime.timedelta(minutes=n)


def update(playing: list[Playing], now: datetime.datetime):
    presence.update("1234", "discordguy", playing, now)


def play(playing: list[Playing], start: float, end: float):
    """
    Seen playing from minute `start` to `end`, checked every minute like the check loop
    """
    for m in range(int(start), int(end) + 1):
        update(playing, T0 + minutes(m))


def presence_history() -> list[str]:
    return [
        h.message
        for h in DiscordHistory.select()
        .where(DiscordHistory.user == "1234", DiscordHistory.event == "presence")
        .order_by(DiscordHistory.id)
    ]


def activities() -> list[Activity]:
    return list(Activity.select().order_by(Activity.timestamp))


class TestDiscordPresence:
    def test_start_check_in_and_stop(self):
        play([Playing("Some Game", "ps5", T0)], 1, 3)

        # still playing, nothing stored yet
        assert Activity.select().count() == 0
        stored = DiscordPresence.get()
        # first seen a minute after Discord says they started
        assert stored.get_started() == T0 + minutes(1)
        assert stored.get_discord_started() == T0
        assert stored.get_last_seen() == T0 + minutes(3)

        update([], T0 + minutes(4))

        assert DiscordPresence.select().count() == 0
        [activity] = activities()
        assert activity.get_game().get_name() == "Some Game"
        assert activity.get_platform().get_abbreviation() == "ps5"
        assert activity.get_user() == User.get(User.discord_id == "1234")
        # Discord's start is earlier than ours, so it wins
        assert activity.get_started() == T0
        assert activity.get_ended() == T0 + minutes(4)
        assert any(
            "Activity source: Discord presence" in h
            and "duration: 240, first seen: 2026-11-22T12:01:00Z, Discord start: 2026-11-22T12:00:00Z, ended: 2026-11-22T12:04:00Z (stopped playing)"
            in h
            for h in activity.get_history()
        )
        assert presence_history() == [
            "Started playing 'Some Game' (ps5), Discord start: 2026-11-22T12:00:00Z",
            f"Stopped playing 'Some Game' (ps5) after 240 seconds (stopped playing): stored in activity {activity.get_id()}",
        ]

    def test_new_user_is_created_when_they_start_playing(self):
        update([], T0)
        assert User.get_or_none(User.discord_id == "1234") is None

        update([Playing("Some Game", "ps5", T0)], T0 + minutes(1))

        user = User.get(User.discord_id == "1234")
        assert user.get_name() == "discordguy"
        assert Activity.select().count() == 0
        assert any(
            "Created when Discord presence saw them playing" in h
            for h in user.get_history()
        )

    def test_switching_games(self):
        play([Playing("First", "ps5", T0)], 0, 29)
        update([Playing("Second", "ps5", T0 + minutes(30))], T0 + minutes(30))

        [first] = activities()
        assert first.get_game().get_name() == "First"
        assert first.get_seconds() == 30 * 60
        assert any("(started something else)" in h for h in first.get_history())
        assert DiscordPresence.get().get_game_name() == "Second"

    def test_two_games_at_once(self):
        first = Playing("First", "pc", T0)
        second = Playing("Second", "pc", T0 + minutes(10))
        play([first], 0, 9)
        play([first, second], 10, 29)
        assert DiscordPresence.select().count() == 2
        # stops the first, keeps playing the second
        play([second], 30, 59)
        update([], T0 + minutes(60))

        [first_activity, second_activity] = activities()
        assert first_activity.get_game().get_name() == "First"
        assert first_activity.get_started() == T0
        assert first_activity.get_ended() == T0 + minutes(30)
        assert any("(stopped playing)" in h for h in first_activity.get_history())
        assert second_activity.get_game().get_name() == "Second"
        assert second_activity.get_started() == T0 + minutes(10)
        assert second_activity.get_ended() == T0 + minutes(60)

    def test_background_app_is_its_own_session(self):
        # an overlay that runs all day, listed before the game
        overlay = Playing("Overlay", "pc", T0)
        game = Playing("Game", "pc", T0 + minutes(60))
        play([overlay], 0, 59)
        play([overlay, game], 60, 119)
        # the game stops, the overlay keeps going
        play([overlay], 120, 179)
        update([], T0 + minutes(180))

        # by end time
        [game_activity, overlay_activity] = activities()
        assert overlay_activity.get_game().get_name() == "Overlay"
        assert overlay_activity.get_seconds() == 180 * 60
        assert game_activity.get_game().get_name() == "Game"
        assert game_activity.get_started() == T0 + minutes(60)
        assert game_activity.get_seconds() == 60 * 60

    def test_same_game_on_another_platform_is_another_session(self):
        play([Playing("Game", "ps5", T0)], 0, 29)
        update([Playing("Game", "pc", T0 + minutes(30))], T0 + minutes(30))

        [first] = activities()
        assert first.get_platform().get_abbreviation() == "ps5"
        assert DiscordPresence.get().get_platform() == "pc"

    def test_discord_resetting_its_start_keeps_ours(self):
        play([Playing("Game", "ps5", T0)], 0, 29)
        # the game resets Discord's start mid-session
        play([Playing("Game", "ps5", T0 + minutes(30))], 30, 59)

        stored = DiscordPresence.get()
        assert stored.get_started() == T0
        assert stored.get_discord_started() == T0
        update([], T0 + minutes(60))

        [activity] = activities()
        assert activity.get_started() == T0
        assert activity.get_ended() == T0 + minutes(60)

    def test_discord_start_missing_for_a_while_keeps_it(self):
        play([Playing("Game", "ps5", T0)], 0, 9)
        play([Playing("Game", "ps5", None)], 10, 19)

        assert DiscordPresence.get().get_discord_started() == T0

    def test_no_start_from_discord_starts_now(self):
        play([Playing("Game", "ps5", None)], 0, 19)
        update([], T0 + minutes(20))

        [activity] = activities()
        assert activity.get_started() == T0
        assert activity.get_seconds() == 20 * 60

    def test_never_seen_again_after_starting_is_not_stored(self):
        update([Playing("Game", "ps5", None)], T0)
        # bot is down right after
        update([], T0 + minutes(300))

        assert Activity.select().count() == 0
        assert DiscordPresence.select().count() == 0
        assert presence_history()[-1] == (
            "Stopped playing 'Game' (ps5) right away, not stored (not seen since, bot was down)"
        )

    def test_stopped_while_bot_was_down_ends_at_last_seen(self):
        play([Playing("Game", "ps5", T0)], 1, 10)
        # bot is down for hours, then sees they're not playing
        update([], T0 + minutes(300))

        [activity] = activities()
        assert activity.get_started() == T0
        assert activity.get_ended() == T0 + minutes(10)
        assert any(
            "ended: 2026-11-22T12:10:00Z (not seen since, bot was down)" in h
            for h in activity.get_history()
        )

    def test_still_playing_after_bot_was_down_is_one_session(self):
        playing = [Playing("Game", "ps5", T0)]
        play(playing, 1, 10)
        # bot is down for an hour, they're still playing with the same start
        play(playing, 70, 79)
        # the part before the downtime was stored
        assert len(activities()) == 1

        update([], T0 + minutes(80))

        # and merged into the whole session
        [activity] = activities()
        assert activity.get_started() == T0
        assert activity.get_ended() == T0 + minutes(80)

    def test_not_stored_without_sync_permission_says_why(self):
        user, _ = User.from_discord("1234", "discordguy")
        user.remove_permission(Permission.DISCORD_TRACKING)
        user.save()
        play([Playing("Game", "ps5", T0)], 0, 10)
        update([], T0 + minutes(11))

        assert Activity.select().count() == 0
        assert presence_history()[-1] == (
            "Stopped playing 'Game' (ps5) after 660 seconds (stopped playing): "
            "skipped, user doesn't have the discord_tracking permission"
        )

    def test_duration_is_rounded(self):
        # a hair under 8 hours is 8 hours
        play([Playing("Game", "ps5", T0)], 1, 8 * 60 - 1)
        update([], T0 + minutes(8 * 60) - datetime.timedelta(milliseconds=400))

        assert [a.get_seconds() for a in activities()] == [8 * 60 * 60]

    def test_new_game_and_platform(self):
        play([Playing("Some Game with Medal", "pc", T0)], 0, 9)
        update([], T0 + minutes(10))

        [activity] = activities()
        # " with Medal" suffix is stripped
        assert activity.get_game().get_name() == "Some Game"
        # an admin hasn't looked at it, the site shows it as pending
        assert activity.get_game().get_approved() is False
        # pc gets mapped to the users pc platform
        assert activity.get_platform().get_abbreviation() == "pc"
        # nobody made these, the tracker did
        for model in [activity.get_user(), activity.get_game(), activity]:
            entries = model.get_history_entries()
            assert entries
            assert all(h.get_actor() is None for h in entries)

    def test_existing_user_with_another_name(self, make_user):
        user, _ = make_user("othername", discord_id="1234")
        play([Playing("Game", "ps5", T0)], 0, 9)
        update([], T0 + minutes(10))

        assert User.select().count() == 1
        [activity] = activities()
        assert activity.get_user() == user

    def test_matches_existing_game_by_alias(self, make_game):
        game = make_game("The Real Name", aliases=["Discord Name"])
        play([Playing("Discord Name", "ps5", T0)], 0, 9)
        update([], T0 + minutes(10))

        assert Game.select().count() == 1
        [activity] = activities()
        assert activity.get_game() == game

    def test_skips_blank_game_names(self):
        play([Playing("\u3164\u3164\u3164", "pc", T0)], 0, 9)
        update([], T0 + minutes(10))

        assert Game.select().count() == 0
        assert Activity.select().count() == 0
