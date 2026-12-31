import datetime

import pytest
from peewee import PostgresqlDatabase

from conftest import DB_PORT
from tpbackend import evolutions
from tpbackend.storage import (
    Game,
    History,
    LiveActivity,
    Platform,
    User,
)
from tpbackend.storage import db as tp_db
from tpbackend.utils2 import now


def connect_params() -> dict:
    params = dict(tp_db.connect_params)
    params["port"] = DB_PORT
    return params


@pytest.fixture
def scratch_db():
    """an empty database next to the e2e one, dropped afterwards"""
    admin = PostgresqlDatabase("postgres", **connect_params())
    admin.connect()
    admin.execute_sql("DROP DATABASE IF EXISTS evolutions_scratch")
    admin.execute_sql("CREATE DATABASE evolutions_scratch")
    yield "evolutions_scratch"
    admin.execute_sql("DROP DATABASE evolutions_scratch WITH (FORCE)")
    admin.close()


class TestEvolutions:
    def test_backend_applied_everything_on_startup(self, db):
        newest = max(evolutions.numbered(evolutions.EVOLUTIONS_DIR))
        applied = tp_db.execute_sql("SELECT max(id) FROM evolutions").fetchone()[0]
        assert applied == newest
        # 2.sql dropped this
        columns = [c.name for c in tp_db.get_columns("game")]
        assert "sgdb_grid_id" not in columns
        # 3.sql dropped this, default permissions come from code
        permissions_default = tp_db.execute_sql(
            "SELECT column_default FROM information_schema.columns "
            "WHERE table_name = 'user' AND column_name = 'permissions'"
        ).fetchone()[0]
        assert permissions_default is None

    def test_running_again_does_nothing(self, db):
        before = tp_db.execute_sql("SELECT count(*) FROM evolutions").fetchone()[0]
        evolutions.apply(tp_db.database, **connect_params())
        after = tp_db.execute_sql("SELECT count(*) FROM evolutions").fetchone()[0]
        assert before == after

    def test_existing_tables_without_evolutions_table(self, scratch_db):
        # 1.sql fails on the existing table and is rolled back
        scratch = PostgresqlDatabase(scratch_db, **connect_params())
        scratch.execute_sql("CREATE TABLE game (id integer)")

        with pytest.raises(Exception, match="already exists"):
            evolutions.apply(scratch_db, **connect_params())

        assert scratch.execute_sql("SELECT count(*) FROM evolutions").fetchone()[0] == 0
        assert not scratch.table_exists("activity")
        scratch.close()

    def test_continues_from_recorded_evolution(self, scratch_db):
        # an existing database, told once that it's at evolution 1
        scratch = PostgresqlDatabase(scratch_db, **connect_params())
        # just what the evolutions after 1 touch
        scratch.execute_sql(
            "CREATE TABLE game (id integer PRIMARY KEY, sgdb_grid_id integer, sgdb_id integer, image_url varchar, igdb_id integer)"
        )
        scratch.execute_sql(
            "INSERT INTO game (id, image_url) VALUES (1, '-'), (2, 'http://x/a.png'), (3, NULL)"
        )
        scratch.execute_sql(
            "CREATE TABLE \"user\" (id integer PRIMARY KEY, name varchar, display_name varchar, discord_id varchar, search varchar, permissions text[] DEFAULT '{commands}', default_platform_id integer, pc_platform varchar DEFAULT 'win')"
        )
        scratch.execute_sql(
            "CREATE TABLE platform (id serial PRIMARY KEY, abbreviation varchar UNIQUE, name varchar, icon varchar, search varchar)"
        )
        scratch.execute_sql(
            "CREATE TABLE history (id serial, timestamp timestamptz DEFAULT now(), game_id integer, user_id integer, platform_id integer, activity_id integer, message text)"
        )
        scratch.execute_sql(
            "CREATE TABLE liveactivity (id serial PRIMARY KEY, user_id integer)"
        )
        scratch.execute_sql(
            "CREATE TABLE evolutions (id integer PRIMARY KEY, applied timestamptz NOT NULL DEFAULT now())"
        )
        scratch.execute_sql("INSERT INTO evolutions (id) VALUES (1)")
        scratch.execute_sql(
            "INSERT INTO \"user\" (id, permissions) VALUES (1, '{commands}'), (2, '{commands,show_name}'), (3, NULL)"
        )

        evolutions.apply(scratch_db, **connect_params())

        assert "sgdb_grid_id" not in [c.name for c in scratch.get_columns("game")]
        # 5.sql dropped the default platform
        assert "default_platform_id" not in [
            c.name for c in scratch.get_columns("user")
        ]
        # 6.sql turned image_url '-' into cover_disabled
        games = scratch.execute_sql(
            "SELECT cover_disabled FROM game ORDER BY id"
        ).fetchall()
        assert games == [(True,), (False,), (False,)]
        # 9.sql dropped SteamGridDB and image urls
        game_columns = [c.name for c in scratch.get_columns("game")]
        assert "sgdb_id" not in game_columns
        assert "image_url" not in game_columns
        # 7.sql, nothing is nsfw until marked
        assert (
            scratch.execute_sql("SELECT count(*) FROM game WHERE nsfw").fetchone()[0]
            == 0
        )
        # 4.sql gave existing users show_avatar and show_name, once, so 17.sql removed
        # them without forcing anyone anonymous
        permissions = scratch.execute_sql(
            'SELECT permissions FROM "user" ORDER BY id'
        ).fetchall()
        assert [p[0] for p in permissions] == [["commands"], ["commands"], []]
        # 21.sql, 2025's recap was out before releasing them existed
        assert scratch.execute_sql("SELECT year FROM recap").fetchall() == [(2025,)]
        # 22.sql, existing users haven't been seen yet
        assert scratch.execute_sql('SELECT last_active FROM "user"').fetchall() == [
            (None,),
            (None,),
            (None,),
        ]
        # 24.sql, games already on the site are approved, new ones aren't
        assert scratch.execute_sql("SELECT approved FROM game").fetchall() == [
            (True,),
            (True,),
            (True,),
        ]
        scratch.execute_sql("INSERT INTO game (id) VALUES (4)")
        assert scratch.execute_sql(
            "SELECT approved FROM game WHERE id = 4"
        ).fetchone() == (False,)
        # 29.sql dropped the colors of users and games, platforms keep theirs
        for table in ("user", "game"):
            columns = [c.name for c in scratch.get_columns(table)]
            assert "color_primary" not in columns
            assert "color_secondary" not in columns
        newest = max(evolutions.numbered(evolutions.EVOLUTIONS_DIR))
        assert (
            scratch.execute_sql("SELECT max(id) FROM evolutions").fetchone()[0]
            == newest
        )
        scratch.close()


class TestEvolution12:
    """adds the pc platform, users who never picked a pc platform go from win to it"""

    def test_moves_users_who_never_changed_it(self, db):
        never_changed = User.create(name="never", pc_platform="win")
        changed_back = User.create(name="changed_back", pc_platform="win")
        changed_back.set_pc_platform("linux")
        changed_back.set_pc_platform("win")
        changed_back.save()
        on_mac = User.create(name="mac", pc_platform="mac")

        # like the evolutions runner, execute_sql would trip on the % in LIKE
        tp_db.cursor().execute((evolutions.EVOLUTIONS_DIR / "12.sql").read_text())

        assert User.get_by_id(never_changed.get_id()).get_pc_platform() == "pc"
        assert User.get_by_id(changed_back.get_id()).get_pc_platform() == "win"
        assert User.get_by_id(on_mac.get_id()).get_pc_platform() == "mac"
        assert History.select().where(History.user == never_changed).count() == 0

        pc = Platform.get(Platform.abbreviation == "pc")
        assert pc.get_name() == "PC"
        # new users get it too
        assert User.create(name="new").get_pc_platform() == "pc"


class TestEvolution13:
    """history gets an actor, backfilled from messages that named the admin"""

    def history(self, message: str, seconds_ago: float = 0, **about) -> History:
        timestamp = now() - datetime.timedelta(seconds=seconds_ago)
        return History.create(message=message, timestamp=timestamp, **about)

    def run(self):
        tp_db.cursor().execute((evolutions.EVOLUTIONS_DIR / "13.sql").read_text())

    def test_edited_by_admin(self, db):
        admin = User.create(name="djs")
        game = Game.create(name="TitaniumRP")
        other = Game.create(name="Other")
        created = self.history("Created during Oblivionis sync", 300, game=game)
        parent = self.history(
            "Parent changed from None to 'FiveM' (9)", 0.01, game=game
        )
        name = self.history("Name changed from 'a' to 'b'", 0.01, game=game)
        not_this_game = self.history("Name changed", 0.01, game=other)
        edited = self.history("Edited by admin djs", game=game)

        self.run()

        def actor(h: History):
            return History.get_by_id(h.get_id()).get_actor()

        assert actor(parent) == admin
        assert actor(name) == admin
        assert actor(created) is None
        assert actor(not_this_game) is None
        assert actor(edited) == admin

    def test_other_messages(self, db):
        admin = User.create(name="djs")
        bob = User.create(name="bob")
        added = self.history("User added by admin djs", user=bob)
        revoked = self.history("Revoked 2 tokens (admin djs)", user=bob)
        token = self.history("Token ab...cd generated by admin djs", user=bob)
        sgdb = self.history(
            f"Game added by SGDB ID by user {admin.get_id()}",
            game=Game.create(name="x"),
        )

        igdb = self.history(
            f"Game added by IGDB ID by user {admin.get_id()}",
            game=Game.create(name="y"),
        )

        self.run()

        for h in [added, revoked, token, sgdb, igdb]:
            assert History.get_by_id(h.get_id()).get_actor() == admin
        # messages are kept as they were
        assert History.get_by_id(added.get_id()).message == "User added by admin djs"

    def test_unknown_or_ambiguous_name_is_left_alone(self, db):
        User.create(name="twice")
        User.create(name="twice")
        bob = User.create(name="bob")
        gone = self.history("User added by admin someone", user=bob)
        ambiguous = self.history("Permissions set by admin twice", user=bob)

        self.run()

        for h in [gone, ambiguous]:
            assert History.get_by_id(h.get_id()).get_actor() is None


class TestEvolution17:
    """show_name and show_avatar become force_anonymous when either was removed"""

    def test_force_anonymous(self, db):
        def user(permissions):
            return User.create(name="x", permissions=permissions)

        both = user(["commands", "show_name", "show_avatar"])
        no_avatar = user(["commands", "show_name"])
        no_name = user(["show_avatar"])
        neither = user([])

        tp_db.execute_sql((evolutions.EVOLUTIONS_DIR / "17.sql").read_text())

        def permissions(u):
            return User.get_by_id(u.get_id()).get_permissions()

        assert permissions(both) == ["commands"]
        assert permissions(no_avatar) == ["commands", "force_anonymous"]
        assert permissions(no_name) == ["force_anonymous"]
        assert permissions(neither) == ["force_anonymous"]


class TestEvolution18:
    """oblivionis_sync is renamed to discord_tracking"""

    def test_rename(self, db):
        def user(permissions):
            return User.create(name="x", permissions=permissions)

        synced = user(["commands", "oblivionis_sync", "manual_activity"])
        not_synced = user(["commands"])
        empty = user(None)

        tp_db.execute_sql((evolutions.EVOLUTIONS_DIR / "18.sql").read_text())

        def permissions(u):
            return User.get_by_id(u.get_id()).get_permissions()

        assert permissions(synced) == [
            "commands",
            "discord_tracking",
            "manual_activity",
        ]
        assert permissions(not_synced) == ["commands"]
        # array_replace keeps NULL as NULL
        assert permissions(empty) is None


class TestEvolution25:
    """force_anonymous becomes force_username and hide_avatar, anonymous stays"""

    def test_split(self, db):
        def user(permissions):
            return User.create(name="x", permissions=permissions)

        forced = user(["commands", "force_anonymous"])
        both = user(["anonymous", "force_anonymous"])
        opt_in = user(["anonymous"])
        empty = user(None)

        tp_db.execute_sql((evolutions.EVOLUTIONS_DIR / "25.sql").read_text())

        def permissions(u):
            return User.get_by_id(u.get_id()).get_permissions()

        assert permissions(forced) == ["commands", "force_username", "hide_avatar"]
        assert permissions(both) == ["anonymous", "force_username", "hide_avatar"]
        assert permissions(opt_in) == ["anonymous"]
        assert permissions(empty) is None


class TestEvolution27:
    """long_sessions is gone"""

    def test_removed(self, db):
        def user(permissions):
            return User.create(name="x", permissions=permissions)

        long = user(["commands", "long_sessions", "manual_activity"])
        other = user(["commands"])
        empty = user(None)

        tp_db.execute_sql((evolutions.EVOLUTIONS_DIR / "27.sql").read_text())

        def permissions(u):
            return User.get_by_id(u.get_id()).get_permissions()

        assert permissions(long) == ["commands", "manual_activity"]
        assert permissions(other) == ["commands"]
        assert permissions(empty) is None


class TestEvolution28:
    """hide_playing and show_nsfw are gone"""

    def test_removed(self, db):
        def user(permissions):
            return User.create(name="x", permissions=permissions)

        both = user(["commands", "hide_playing", "private", "show_nsfw"])
        other = user(["commands"])
        empty = user(None)

        tp_db.execute_sql((evolutions.EVOLUTIONS_DIR / "28.sql").read_text())

        def permissions(u):
            return User.get_by_id(u.get_id()).get_permissions()

        assert permissions(both) == ["commands", "private"]
        assert permissions(other) == ["commands"]
        assert permissions(empty) is None


class TestEvolution30:
    """display names and force_username are gone, also from the search"""

    def test_removed(self, db):
        def user(**kwargs):
            return User.create(name="Alice", **kwargs)

        forced = user(discord_id="1234", permissions=["commands", "force_username"])
        no_discord = user(permissions=["commands"])
        empty = user(permissions=None)
        tp_db.execute_sql('ALTER TABLE "user" ADD COLUMN display_name varchar(255)')
        tp_db.execute_sql(
            """UPDATE "user" SET display_name = 'Old', search = 'has old in it'"""
        )

        tp_db.execute_sql((evolutions.EVOLUTIONS_DIR / "30.sql").read_text())

        def reloaded(u):
            return User.get_by_id(u.get_id())

        assert reloaded(forced).get_permissions() == ["commands"]
        assert reloaded(no_discord).get_permissions() == ["commands"]
        assert reloaded(empty).get_permissions() is None
        for u in (forced, no_discord, empty):
            assert reloaded(u).search == u.build_search()
        assert "display_name" not in [c.name for c in tp_db.get_columns("user")]


class TestEvolution31:
    """manual_activity is split into add_playtime, live_playtime and edit_activity"""

    def test_split(self, db):
        def user(permissions):
            return User.create(name="x", permissions=permissions)

        allowed = user(["commands", "manual_activity", "discord_tracking"])
        blocked = user(["commands", "discord_tracking"])
        empty = user(None)

        tp_db.execute_sql((evolutions.EVOLUTIONS_DIR / "31.sql").read_text())

        def permissions(u):
            return User.get_by_id(u.get_id()).get_permissions()

        assert permissions(allowed) == [
            "commands",
            "discord_tracking",
            "add_playtime",
            "live_playtime",
            "edit_activity",
        ]
        assert permissions(blocked) == ["commands", "discord_tracking"]
        assert permissions(empty) is None

    def test_live_sessions_without_permission_are_discarded(
        self, db, make_game, make_platform
    ):
        game = make_game()
        platform = make_platform("pc")

        def live(permissions):
            user = User.create(name="x", permissions=permissions)
            return LiveActivity.create(
                user=user, game=game, platform=platform, started=now()
            )

        allowed = live(["manual_activity"])
        live(["commands"])
        live(None)

        tp_db.execute_sql((evolutions.EVOLUTIONS_DIR / "31.sql").read_text())

        assert [a.get_id() for a in LiveActivity.select()] == [allowed.get_id()]
