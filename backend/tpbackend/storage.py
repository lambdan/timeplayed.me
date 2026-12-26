import asyncio
import uuid
import os
import logging
from typing import Callable, cast
from datetime import datetime, timedelta

from peewee import (
    BlobField,
    fn,
    JOIN,
    BooleanField,
    CharField,
    DateTimeField,
    ForeignKeyField,
    IntegerField,
    Model,
    TextField,
    AutoField,
    UUIDField,
)
from playhouse.postgres_ext import PostgresqlExtDatabase, ArrayField
from tpbackend.history_actor import get_history_actor
from tpbackend.permissions import DEFAULT_PERMISSIONS, Permission

from tpbackend.utils2 import dt_to_ts, is_blank, js_iso, now_iso, assertTimezone, now

logger = logging.getLogger("storage_v2")


class CustomDb(PostgresqlExtDatabase):
    def connect(self, reuse_if_open=True):
        connected = super().connect(reuse_if_open)
        if connected:
            # trigger on_connect for all models to do any initialization (like resetting sequences)
            Platform.on_connect()
            User.on_connect()
            Game.on_connect()
            Activity.on_connect()
            LiveActivity.on_connect()
            DiscordPresence.on_connect()
            DiscordHistory.on_connect()
            History.on_connect()
            Token.on_connect()

        return connected


db = CustomDb(
    os.environ.get("TIMEPLAYED_DB", "storage_v2"),
    user=os.environ.get("DB_USER"),
    password=os.environ.get("DB_PASSWORD"),
    host=os.environ.get("DB_HOST"),
)


def reset_sequence(model):
    table = model._meta.table_name
    pk_field = model._meta.primary_key
    sequence_name = f"{table}_{pk_field.name}_seq"
    max_id = model.select(fn.MAX(pk_field)).scalar() or 0
    new_max_id = int(max_id) + 1
    model._meta.database.execute_sql(
        f"SELECT setval('{sequence_name}', {new_max_id}, false);"
    )
    logger.info(f"Reset sequence for {table} to {new_max_id}.")


class BaseModel(Model):
    class Meta:
        database = db

    @classmethod
    def on_connect(cls):
        pass


#################
#### Mixins #####
#################


class IdMixin(BaseModel):
    id = AutoField()

    __has_reset_sequence = False

    def get_id(self) -> int:
        return cast(int, self.id)

    @classmethod
    def on_connect(cls):
        # logger.info(f"{cls.__name__}: on_connect {cls.__has_reset_sequence}")
        if not cls.__has_reset_sequence:
            reset_sequence(cls)
            cls.__has_reset_sequence = True
        super().on_connect()


class HistoryMixin(BaseModel):
    created = DateTimeField(default=lambda: now())
    updated = DateTimeField(default=lambda: now())
    # history = ArrayField(TextField, default=lambda: [])  # type: ignore
    # history is now in a separate table, with foreign key to the model

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # per-instance, a class-level list would be shared between all models
        self.pending_history = []

    def save(self, *args, **kwargs):
        self.updated = now()

        # write all pending history
        activity = self.get_id() if isinstance(self, Activity) else None
        game = self.get_id() if isinstance(self, Game) else None
        user = self.get_id() if isinstance(self, User) else None
        platform = self.get_id() if isinstance(self, Platform) else None
        for h in self.pending_history:
            History.create(
                activity=activity,
                game=game,
                user=user,
                platform=platform,
                actor=h["actor"],
                message=h["message"],
                timestamp=h["timestamp"],
            )
        self.pending_history.clear()

        return super().save(*args, **kwargs)

    def get_created(self) -> datetime:
        return assertTimezone(self.created)

    def get_updated(self) -> datetime:
        # hmm, could just return latest history...
        return assertTimezone(self.updated)

    def get_history_entries(self) -> list["History"]:
        # backref, with the actor joined in so it's one query
        Actor = User.alias()
        query = (
            self.history.select(History, Actor)  # type: ignore
            .join(Actor, JOIN.LEFT_OUTER, on=(History.actor == Actor.id))  # type: ignore
            .order_by(History.timestamp, History.id)
        )
        return list(query)

    def get_history(self) -> list[str]:
        return [str(entry) for entry in self.get_history_entries()]

    def add_history(self, message: str):
        self.pending_history.append(
            {"message": message, "timestamp": now(), "actor": get_history_actor()}
        )


# called with every new user, game and platform
created_listeners: list[Callable[["User | Game | Platform"], None]] = []


class AnnouncedMixin(BaseModel):
    @classmethod
    def create(cls, **query):
        # get_or_create ends up here too
        created = super().create(**query)
        for listener in created_listeners:
            listener(created)
        return created


class SearchMixin(BaseModel):
    search = CharField(default="")

    def save(self, *args, **kwargs):
        self.search = self.build_search()[:255]  # varchar(255)
        logger.info(f"Updated search: '{self.search}'")
        return super().save(*args, **kwargs)

    def build_search(self) -> str:
        """
        Return string to be used for searching
        """
        raise NotImplementedError(
            f"missing build_search implementation: {self.__class__.__name__}"
        )


class HiddenMixin(BaseModel):
    hidden = BooleanField(default=False)

    def get_hidden(self) -> bool:
        return cast(bool, self.hidden)

    def set_hidden(self, hidden: bool):
        old_hidden = self.get_hidden()
        self.hidden = cast(BooleanField, hidden)
        # if we have a history mixin, add to history
        if isinstance(self, HistoryMixin):
            self.add_history(f"Hidden changed from {old_hidden} to {hidden}")


####################
###### Models ######
####################


class S3Bucket(BaseModel):
    """
    an S3 bucket we keep files in. New files go to the one in the S3_* settings, older ones
    stay where they are. see tpbackend/files/storage.py
    """

    id = AutoField()
    endpoint = TextField()
    region = TextField()
    name = TextField()

    class Meta:
        table_name = "s3_bucket"

    def get_id(self) -> int:
        return cast(int, self.id)

    def get_endpoint(self) -> str:
        return cast(str, self.endpoint)

    def get_region(self) -> str:
        return cast(str, self.region)

    def get_name(self) -> str:
        return cast(str, self.name)


class S3File(BaseModel):
    """an object in one of our buckets, and what's in it"""

    id = UUIDField(primary_key=True, default=uuid.uuid4)
    bucket = ForeignKeyField(S3Bucket, column_name="bucket_id")
    key = TextField()
    content_type = CharField()
    size = IntegerField()
    sha256 = CharField()
    created = DateTimeField(default=lambda: now())

    class Meta:
        table_name = "s3_file"

    def get_bucket_id(self) -> int:
        return cast(int, self.bucket_id)  # type: ignore[attr-defined]

    def get_key(self) -> str:
        return cast(str, self.key)

    def get_content_type(self) -> str:
        return cast(str, self.content_type)

    def get_size(self) -> int:
        return cast(int, self.size)

    def get_sha256(self) -> str:
        return cast(str, self.sha256)


class File(BaseModel):
    """
    A file we keep. The bytes, and what they are (type, size, checksum), are an S3File.
    Only subclasses get a table
    """

    id = UUIDField(primary_key=True, default=uuid.uuid4)
    created = DateTimeField(default=lambda: now())
    s3_file = ForeignKeyField(S3File, column_name="s3_file_id")

    def get_s3_file(self) -> S3File:
        return cast(S3File, self.s3_file)

    def get_id(self) -> str:
        return str(self.id)

    def get_content_type(self) -> str:
        return self.get_s3_file().get_content_type()

    def get_size(self) -> int:
        return self.get_s3_file().get_size()


class ImageFile(File):
    """an image, downloaded from elsewhere (like a cover) or uploaded"""

    # where it was downloaded from, None for uploads and versions
    source = TextField(null=True, unique=True)
    width = IntegerField()
    height = IntegerField()
    # for versions of an image (like "display", smaller for the site): the image it was made from.
    # see tpbackend/files/images.py
    original = ForeignKeyField(
        "self",
        null=True,
        backref="versions",
        on_delete="CASCADE",
        column_name="original",
    )
    version = CharField(null=True)

    def get_source(self) -> str | None:
        return cast(str | None, self.source)

    def get_width(self) -> int:
        return cast(int, self.width)

    def get_height(self) -> int:
        return cast(int, self.height)

    def get_original(self) -> "ImageFile | None":
        return cast(ImageFile | None, self.original)

    def get_version(self) -> str | None:
        return cast(str | None, self.version)


class Platform(AnnouncedMixin, IdMixin, HistoryMixin, SearchMixin):
    """
    Platform (V2)
    """

    abbreviation = CharField(unique=True)
    name = CharField(null=True)
    color_primary = CharField(null=True, column_name="color_primary")
    color_secondary = CharField(null=True, column_name="color_secondary")
    icon = CharField(null=True)
    # the parent's stats include its children, eg Windows and Steam Deck under PC
    parent = ForeignKeyField(
        "self", null=True, default=None, backref="children", on_delete="SET NULL"
    )

    def get_parent(self) -> "Platform | None":
        return cast(Platform | None, self.parent)

    def set_parent(self, new_parent: "Platform | None"):
        if new_parent == self.get_parent():
            raise ValueError("No change")
        if new_parent:
            if self.get_id() == new_parent.get_id():
                raise ValueError("Platform cannot be its own parent")
            if any(c.get_id() == new_parent.get_id() for c in self.get_children()):
                raise ValueError("Platform cannot be parent of a child")
        old_parent = self.get_parent()
        old_parent_name = "None"
        if old_parent:
            old_parent_name = (
                f"'{old_parent.get_abbreviation()}' ({old_parent.get_id()})"
            )
        self.parent = cast(ForeignKeyField, new_parent)
        new_parent_name = "None"
        if new_parent:
            new_parent_name = (
                f"'{new_parent.get_abbreviation()}' ({new_parent.get_id()})"
            )
        self.add_history(f"Parent changed from {old_parent_name} to {new_parent_name}")

    def get_children(self, recursive=True) -> list["Platform"]:
        children = []
        for c in cast(list[Platform], list(self.children)):  # type: ignore
            children.append(c)
            if recursive:
                children.extend(c.get_children())
        return children

    def get_abbreviation(self) -> str:
        return cast(str, self.abbreviation)

    def set_abbreviation(self, abbreviation: str):
        old_abbr = self.get_abbreviation()
        self.abbreviation = abbreviation
        self.add_history(f"Abbreviation changed from '{old_abbr}' to '{abbreviation}'")

    def get_name(self) -> str | None:
        return cast(str | None, self.name)

    def set_name(self, name: str | None):
        old_name = self.get_name()
        self.name = name
        self.add_history(f"Name changed from '{old_name}' to '{name}'")

    def get_color_primary(self) -> str | None:
        return cast(str | None, self.color_primary)

    def set_color_primary(self, color: str | None):
        old_color = self.get_color_primary()
        self.color_primary = color
        self.add_history(f"Primary color changed from '{old_color}' to '{color}'")

    def get_color_secondary(self) -> str | None:
        return cast(str | None, self.color_secondary)

    def set_color_secondary(self, color: str | None):
        old_color = self.get_color_secondary()
        self.color_secondary = color
        self.add_history(f"Secondary color changed from '{old_color}' to '{color}'")

    def get_icon(self) -> str | None:
        return cast(str | None, self.icon)

    def set_icon(self, icon: str | None):
        old_icon = self.get_icon()
        self.icon = icon
        self.add_history(f"Icon changed from '{old_icon}' to '{icon}'")

    def build_search(self) -> str:
        return f"{self.get_id()} {self.get_abbreviation()} {self.get_name() or ''}".strip().lower()


LAST_ACTIVE_PRECISION = timedelta(minutes=5)


class User(AnnouncedMixin, IdMixin, HistoryMixin, SearchMixin):
    """
    User (V2)
    """

    discord_id = CharField(unique=True, null=True)
    name = CharField()
    display_name = CharField(null=True)
    pc_platform = CharField(default="pc")
    permissions = ArrayField(TextField, default=lambda: list(DEFAULT_PERMISSIONS))  # type: ignore
    # for the user's tiles, like a game's: background and text, hex without #
    color_primary = CharField(null=True, default=None)
    color_secondary = CharField(null=True, default=None)
    # when they last used the API, messaged the bot or their Discord presence changed,
    # see mark_active
    last_active = DateTimeField(null=True, default=None)

    @classmethod
    def from_discord(cls, discord_id: str | int, name: str) -> tuple["User", bool]:
        """
        The user with this Discord ID, created with `name` if there is none yet.
        Discord usernames can change, so only the ID is used to find the user
        """
        user = cls.get_or_none(cls.discord_id == str(discord_id))
        if user:
            return user, False
        return cast(User, cls.create(discord_id=str(discord_id), name=name)), True

    def get_discord_id(self) -> str | None:
        return cast(str | None, self.discord_id)

    def get_last_active(self) -> datetime | None:
        if self.last_active is None:
            return None
        return assertTimezone(self.last_active)

    def mark_active(self):
        """
        They did something themselves. Written at most every few minutes, not on every
        request, and without touching `updated`
        """
        current = now()
        last_active = self.get_last_active()
        if last_active and current - last_active < LAST_ACTIVE_PRECISION:
            return
        User.update(last_active=current).where(User.id == self.get_id()).execute()  # type: ignore
        # so a later save() in the same request doesn't write the old value back
        self.last_active = current

    @classmethod
    def mark_active_by_discord_id(cls, discord_id: str):
        """like mark_active, for when there's only their Discord ID"""
        current = now()
        cls.update(last_active=current).where(
            (cls.discord_id == discord_id)
            & (
                cls.last_active.is_null()  # type: ignore
                | (cls.last_active < current - LAST_ACTIVE_PRECISION)
            )
        ).execute()

    def set_discord_id(self, discord_id: str | None):
        old_discord_id = self.get_discord_id()
        self.discord_id = cast(CharField, discord_id)
        self.add_history(
            f"Discord ID changed from '{old_discord_id}' to '{discord_id}'"
        )

    def get_name(self) -> str:
        return cast(str, self.name)

    def set_name(self, name: str):
        old_name = self.get_name()
        self.name = name
        self.add_history(f"Name changed from '{old_name}' to '{name}'")

    def get_display_name(self) -> str:
        """
        Returns display name if set, otherwise regular name
        """
        if self.display_name:
            return cast(str, self.display_name)
        return self.get_name()

    def set_display_name(self, display_name: str | None):
        old_display_name = self.get_display_name()
        self.display_name = display_name
        self.add_history(
            f"Display name changed from '{old_display_name}' to '{display_name}'"
        )

    def sync_name(self, new_name: str):
        """Keeps the name the same as the Discord username, which can be changed"""
        new_name = new_name.strip()
        if not new_name or new_name == self.get_name():
            return
        old_name = self.get_name()
        self.set_name(new_name)
        self.save()
        logger.info(
            "Synced new name for user %s: '%s' -> '%s'",
            self.get_id(),
            old_name,
            new_name,
        )

    def sync_display_name(self, new_display_name: str):
        new_display_name = new_display_name.strip()
        if is_blank(new_display_name):
            # shown as nothing on the site, so the username is shown instead
            if self.display_name is not None:
                self.set_display_name(None)
                self.save()
            return
        if new_display_name != self.get_display_name():
            self.set_display_name(new_display_name)
            self.save()
            logger.info(
                "Synced new display name for user %s %s: '%s'",
                self.get_id(),
                self.get_name(),
                new_display_name,
            )
        else:
            logger.info(
                "Display name for user %s %s is already up to date: '%s'",
                self.get_id(),
                self.get_name(),
                new_display_name,
            )

    def get_pc_platform(self) -> str:
        return cast(str, self.pc_platform)

    def set_pc_platform(self, pc_platform: str):
        old_pc_platform = self.get_pc_platform()
        self.pc_platform = cast(CharField, pc_platform)
        self.add_history(
            f"PC platform changed from '{old_pc_platform}' to '{pc_platform}'"
        )

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def add_permission(self, permission: str) -> bool:
        """
        Returns true if permission was added, false if user already had permission.
        """
        if not self.has_permission(permission):
            self.permissions.append(permission)  # type: ignore
            self.add_history(f"Added permission '{permission}'")
            return True
        return False

    def remove_permission(self, permission: str) -> bool:
        """
        Returns true if permission was removed, false if user didn't have permission.
        """
        if self.has_permission(permission):
            self.permissions.remove(permission)  # type: ignore
            self.add_history(f"Removed permission '{permission}'")
            return True
        return False

    def get_permissions(self) -> list[str]:
        return cast(list[str], self.permissions)

    def get_color_primary(self) -> str | None:
        return cast(str | None, self.color_primary)

    def set_color_primary(self, color: str | None):
        old_color = self.get_color_primary()
        self.color_primary = color
        if old_color != color:
            self.add_history(f"Primary color changed from '{old_color}' to '{color}'")

    def get_color_secondary(self) -> str | None:
        return cast(str | None, self.color_secondary)

    def set_color_secondary(self, color: str | None):
        old_color = self.get_color_secondary()
        self.color_secondary = color
        if old_color != color:
            self.add_history(f"Secondary color changed from '{old_color}' to '{color}'")

    def is_anonymous(self) -> bool:
        """name, avatar and Discord ID hidden on the site, set by the user"""
        return self.has_permission(Permission.ANONYMOUS)

    def hides_avatar(self) -> bool:
        """the default avatar on the site, set by the user (anonymous) or an admin"""
        return self.is_anonymous() or self.has_permission(Permission.HIDE_AVATAR)

    def is_private(self) -> bool:
        """left out of everything public, by the user or an admin"""
        return self.has_permission(Permission.PRIVATE) or self.has_permission(
            Permission.QUARANTINED
        )

    def is_private_to(self, viewer: "User | None") -> bool:
        """private users only show as themselves to themselves, as 'Private' to everyone else"""
        if not self.is_private():
            return False
        return viewer is None or viewer.get_id() != self.get_id()

    def has_activity(self) -> bool:
        # hmm should hidden be filtered here...
        exists = (
            Activity.select()
            .where(
                (Activity.user == self) & (Activity.hidden == False)  # noqa:    E712
            )
            .first()
        )
        return exists is not None

    def build_search(self) -> str:
        return f"{self.get_id()} {self.get_name()} {self.get_display_name()} {self.get_discord_id() or ''}".strip().lower()


PENDING_GAME_NAME = "<pending game>"


class Game(AnnouncedMixin, IdMixin, HistoryMixin, SearchMixin, HiddenMixin):
    """
    Game (V2)
    """

    name = CharField()
    igdb_id = IntegerField(null=True, default=None)
    # the game's page on IGDB, set when IGDB is asked about the game (own, not the parent's)
    igdb_url = TextField(null=True, default=None)
    steam_id = IntegerField(null=True, default=None)
    cover_disabled = BooleanField(default=False)
    nsfw = BooleanField(default=False)
    # looked at by an admin. Games added by Discord sync aren't, the site shows them as pending until then
    approved = BooleanField(default=False)
    aliases = ArrayField(TextField, default=lambda: [])  # type: ignore
    release_year = IntegerField(null=True, default=None)
    parent = ForeignKeyField("self", null=True, default=None, backref="children")
    # for the game's tiles, like a platform's: background and text, hex without #
    color_primary = CharField(null=True, default=None)
    color_secondary = CharField(null=True, default=None)

    def has_cover_art(self) -> bool:
        # turned off counts too, there is nothing to look for
        if self.get_cover_disabled():
            return True
        if self.get_uploaded_cover():
            return True
        # 0 is "not on IGDB", the IGDB ID is the parent's if this game has none
        if self.get_igdb_id():
            return True
        # the parent's uploaded cover is used too
        parent = self.get_parent()
        if parent:
            return parent.has_cover_art()
        return False

    def build_search(self) -> str:
        # id + name + release year + all aliases, lowercased
        parts = [f"{self.get_id()}", self.get_name().strip().lower()]
        if self.get_release_year():
            parts.append(str(self.get_release_year()))
        for a in self.get_aliases():
            x = a.strip().lower()
            current = " ".join(parts)
            if x in current:
                continue  # avoid repeating
            parts.append(x)
        new = " ".join(parts)
        return new

    def get_name(self) -> str:
        return cast(str, self.name)

    def set_name(self, name: str):
        old_name = self.get_name()
        self.name = cast(CharField, name)
        self.add_history(f"Name changed from '{old_name}' to '{name}'")

    def get_igdb_id(self) -> int | None:
        """
        Get IGDB ID (or parents)
        """
        if self.igdb_id is not None:
            return cast(int, self.igdb_id)
        parent = self.get_parent()
        if parent:
            return parent.get_igdb_id()
        return None

    def get_igdb_url(self) -> str | None:
        return cast(str | None, self.igdb_url)

    def set_igdb_id(self, igdb_id: int | None, igdb_url: str | None = None):
        old_igdb_id = self.get_igdb_id()
        if self.igdb_id != igdb_id:
            # it's another game's cover, the new IGDB ID's is fetched instead
            GameCover.deactivate(self.get_id(), GameCover.IGDB)
        self.igdb_id = cast(IntegerField, igdb_id)
        self.igdb_url = cast(TextField, igdb_url)
        self.add_history(f"IGDB ID changed from '{old_igdb_id}' to '{igdb_id}'")

    def get_steam_id(self) -> int | None:
        if self.steam_id is not None:
            return cast(int, self.steam_id)
        parent = self.get_parent()
        if parent:
            return parent.get_steam_id()
        return None

    def set_steam_id(self, steam_id: int | None):
        old_steam_id = self.get_steam_id()
        self.steam_id = cast(IntegerField, steam_id)
        self.add_history(f"Steam ID changed from '{old_steam_id}' to '{steam_id}'")

    def get_cover(self) -> "GameCover | None":
        return GameCover.get_or_none(
            (GameCover.game == self.get_id()) & GameCover.active
        )

    def get_covers(self) -> list["GameCover"]:
        """all the covers it has had, newest first"""
        return list(
            GameCover.select()
            .where(GameCover.game == self.get_id())
            .order_by(GameCover.created.desc(), GameCover.id.desc())
        )

    def get_uploaded_cover(self) -> ImageFile | None:
        cover = self.get_cover()
        if cover and cover.get_source() == GameCover.UPLOAD:
            return cover.get_image()
        return None

    def set_uploaded_cover(self, image: ImageFile | None):
        """
        the image becomes the game's cover, None removes an uploaded one so IGDB's is used
        again. The cover is written right away, the history when the game is saved
        """
        if image:
            GameCover.use(self.get_id(), image, GameCover.UPLOAD)
            self.add_history(f"Cover uploaded ({image.get_id()})")
        else:
            GameCover.deactivate(self.get_id(), GameCover.UPLOAD)
            self.add_history("Uploaded cover removed")

    def use_cover(self, cover: "GameCover"):
        """one of its covers is its cover again"""
        image = cover.get_image()
        GameCover.use(self.get_id(), image, cover.get_source(), cover.get_igdb_id())
        self.add_history(f"Cover changed to {image.get_id()}")

    def get_cover_disabled(self) -> bool:
        return cast(bool, self.cover_disabled)

    def set_cover_disabled(self, cover_disabled: bool):
        old_cover_disabled = self.get_cover_disabled()
        self.cover_disabled = cast(BooleanField, cover_disabled)
        if old_cover_disabled != cover_disabled:
            self.add_history(
                f"Cover disabled changed from {old_cover_disabled} to {cover_disabled}"
            )

    def get_nsfw(self) -> bool:
        """nsfw if this game or a parent is"""
        if self.nsfw:
            return True
        parent = self.get_parent()
        if parent:
            return parent.get_nsfw()
        return False

    def set_nsfw(self, nsfw: bool):
        old_nsfw = bool(self.nsfw)
        self.nsfw = cast(BooleanField, nsfw)
        if old_nsfw != nsfw:
            self.add_history(f"NSFW changed from {old_nsfw} to {nsfw}")

    def get_approved(self) -> bool:
        """approved if this game or a parent is, a parent being ok makes its dlcs and demos ok"""
        if self.approved:
            return True
        parent = self.get_parent()
        if parent:
            return parent.get_approved()
        return False

    def get_public_name(self) -> str:
        """what everyone but admins sees, an unapproved game's name could be anything"""
        if not self.get_approved():
            return PENDING_GAME_NAME
        return self.get_name()

    def get_public_aliases(self) -> list[str]:
        if not self.get_approved():
            return []
        return self.get_aliases()

    def set_approved(self, approved: bool):
        old_approved = bool(self.approved)
        self.approved = cast(BooleanField, approved)
        if old_approved != approved:
            self.add_history(f"Approved changed from {old_approved} to {approved}")

    def get_color_primary(self) -> str | None:
        return cast(str | None, self.color_primary)

    def set_color_primary(self, color: str | None):
        old_color = self.get_color_primary()
        self.color_primary = color
        if old_color != color:
            self.add_history(f"Primary color changed from '{old_color}' to '{color}'")

    def get_color_secondary(self) -> str | None:
        return cast(str | None, self.color_secondary)

    def set_color_secondary(self, color: str | None):
        old_color = self.get_color_secondary()
        self.color_secondary = color
        if old_color != color:
            self.add_history(f"Secondary color changed from '{old_color}' to '{color}'")

    def get_colors(self) -> tuple[str | None, str | None]:
        """
        primary and secondary color: the game's own, else the parent's. Both from the
        same game, a game with only one of them set doesn't mix with the parent's
        """
        if self.get_color_primary() or self.get_color_secondary():
            return self.get_color_primary(), self.get_color_secondary()
        parent = self.get_parent()
        if parent:
            return parent.get_colors()
        return None, None

    def get_aliases(self) -> list[str]:
        if not self.aliases:
            return []
        return cast(list[str], self.aliases)

    def add_alias(self, alias: str) -> bool:
        aliases = self.get_aliases()
        if alias not in aliases:
            self.aliases.append(alias)  # type: ignore
            self.add_history(f"Added alias '{alias}'")
            return True
        return False

    def remove_alias(self, alias: str) -> bool:
        aliases = self.get_aliases()
        if alias in aliases:
            self.aliases.remove(alias)  # type: ignore
            self.add_history(f"Removed alias '{alias}'")
            return True
        return False

    def get_release_year(self) -> int | None:
        return cast(int | None, self.release_year)

    def get_label(self) -> str:
        """name + release year (if we have it)"""
        year = self.get_release_year()
        if year:
            return f"{self.get_name()} ({year})"
        return self.get_name()

    def set_release_year(self, release_year: int | None):
        old_release_year = self.get_release_year()
        self.release_year = cast(IntegerField, release_year)
        self.add_history(
            f"Release year changed from '{old_release_year}' to '{release_year}'"
        )

    def get_hidden(self) -> bool:
        # hide if parent is hidden
        parent = self.get_parent()
        if parent and parent.get_hidden():
            return True
        return super().get_hidden()

    def get_parent(self) -> "Game | None":
        return cast(Game | None, self.parent)

    def set_parent(self, new_parent: "Game | None"):
        if new_parent == self.get_parent():
            raise ValueError("No change")
        if new_parent:
            # avoid self
            if self.get_id() == new_parent.get_id():
                raise ValueError("Game cannot be its own parent")
            # avoid setting parent to a child
            children = self.get_children()
            if any(c.get_id() == new_parent.get_id() for c in children):
                raise ValueError("Game cannot be parent of a child")
        old_parent = self.get_parent()
        old_parent_name = "None"
        if old_parent:
            old_parent_name = f"'{old_parent.get_name()}' ({old_parent.get_id()})"
        self.parent = cast(ForeignKeyField, new_parent)
        new_parent_name = "None"
        if new_parent:
            new_parent_name = f"'{new_parent.get_name()}' ({new_parent.get_id()})"
        self.add_history(f"Parent changed from {old_parent_name} to {new_parent_name}")

    def get_children(self, recursive=True) -> list["Game"]:
        children = []
        for c in cast(list[Game], list(self.children)):  # type: ignore
            children.append(c)
            if recursive:
                for cc in c.get_children():
                    children.append(cc)
        return children

    def user_has_played(self, user: User, include_hidden=False) -> bool:
        query = Activity.select().where(
            (Activity.game == self) & (Activity.user == user)
        )
        if not include_hidden:
            query = query.where(Activity.hidden == False)  # noqa: E712
        return query.exists()

    def platform_has_played(self, platform: Platform) -> bool:
        exists = (
            Activity.select()
            .where(
                (Activity.game == self)
                & (Activity.platform == platform)
                & (Activity.hidden == False)  # noqa: E712
            )
            .first()
        )
        return exists is not None


class GameCover(BaseModel):
    """
    a game's cover: uploaded by an admin, or IGDB's (stored the first time it's looked up,
    see tpbackend/game/cover.py). The image's smaller versions point to the image.
    A game keeps all its covers, once per image. The active one is its cover
    """

    UPLOAD = "upload"
    IGDB = "igdb"

    id = AutoField()
    game = ForeignKeyField(Game, on_delete="CASCADE", column_name="game_id")
    image = ForeignKeyField(ImageFile, on_delete="CASCADE", column_name="image_id")
    source = CharField()
    # for IGDB covers: the IGDB ID it's the cover of
    igdb_id = IntegerField(null=True)
    active = BooleanField(default=True)
    created = DateTimeField(default=lambda: now())

    @staticmethod
    def deactivate(game_id: int, source: str | None = None):
        """the game's active cover becomes history (only if it's from that source)"""
        query = GameCover.update(active=False).where(
            (GameCover.game == game_id) & GameCover.active
        )
        if source:
            query = query.where(GameCover.source == source)
        query.execute()

    @staticmethod
    def use(game_id: int, image: ImageFile, source: str, igdb_id: int | None = None):
        """the image becomes the game's cover. If the game had it before, that row is used"""
        with db.atomic():
            GameCover.deactivate(game_id)
            had_it = (
                GameCover.update(active=True)
                .where(
                    (GameCover.game == game_id) & (GameCover.image == image.get_id())
                )
                .execute()
            )
            if not had_it:
                GameCover.create(
                    game=game_id, image=image, source=source, igdb_id=igdb_id
                )

    class Meta:
        table_name = "game_cover"

    def get_image(self) -> ImageFile:
        return cast(ImageFile, self.image)

    def get_source(self) -> str:
        return cast(str, self.source)

    def get_igdb_id(self) -> int | None:
        return cast(int | None, self.igdb_id)

    def get_active(self) -> bool:
        return cast(bool, self.active)


class Recap(BaseModel):
    """a year whose recap is out, released by an admin"""

    year = IntegerField(primary_key=True)
    released = DateTimeField(default=lambda: now())

    def get_year(self) -> int:
        return cast(int, self.year)

    def get_released(self) -> datetime:
        return assertTimezone(self.released)


class Activity(IdMixin, HistoryMixin, HiddenMixin):
    """
    Activity (V2)
    """

    timestamp = DateTimeField()
    user = ForeignKeyField(User, backref="activities", on_delete="CASCADE")
    game = ForeignKeyField(Game, backref="activities")
    platform = ForeignKeyField(Platform, backref="activities")
    seconds = IntegerField()

    def get_game(self) -> Game:
        return cast(Game, self.game)

    def set_game(self, game: Game):
        old_game = self.get_game()
        self.game = cast(ForeignKeyField, game)
        self.add_history(
            f"Game changed from '{old_game.get_name()}' ({old_game.get_id()}) to '{game.get_name()}' ({game.get_id()})"
        )

    def get_platform(self) -> Platform:
        return cast(Platform, self.platform)

    def set_platform(self, platform: Platform):
        old_platform = self.get_platform()
        self.platform = cast(ForeignKeyField, platform)
        self.add_history(
            f"Platform changed from '{old_platform.abbreviation}' ({old_platform.get_id()}) to '{platform.abbreviation}' ({platform.get_id()})"
        )

    def get_user(self) -> User:
        return cast(User, self.user)

    def set_user(self, user: User):
        old_user = self.get_user()
        self.user = cast(ForeignKeyField, user)
        self.add_history(
            f"User changed from '{old_user.get_name()}' ({old_user.get_id()}) to '{user.get_name()}' ({user.get_id()})"
        )

    def get_seconds(self) -> int:
        return cast(int, self.seconds)

    def set_seconds(self, seconds: int):
        old_seconds = self.get_seconds()
        self.seconds = cast(IntegerField, seconds)
        self.add_history(f"Seconds changed from {old_seconds} to {seconds}")

    def get_datetime(self) -> datetime:
        return assertTimezone(self.timestamp)

    def set_datetime(self, dt: datetime):
        old_date = self.get_datetime()
        self.timestamp = cast(DateTimeField, dt)
        self.add_history(f"Timestamp changed from {js_iso(old_date)} to {js_iso(dt)}")

    def get_timestamp(self) -> int:
        """
        Returns timestamp in milliseconds since epoch
        """
        return int(self.get_datetime().timestamp() * 1000)

    def get_started(self) -> datetime:
        return self.get_datetime() - timedelta(seconds=self.get_seconds())

    def get_ended(self) -> datetime:
        return self.get_datetime()


class LiveActivity(IdMixin):
    user = ForeignKeyField(User, backref="live_activities", on_delete="CASCADE")
    game = ForeignKeyField(Game, backref="live_activities")
    platform = ForeignKeyField(Platform, backref="live_activities")
    started = DateTimeField()

    def get_user(self) -> User:
        return cast(User, self.user)

    def get_game(self) -> Game:
        return cast(Game, self.game)

    def get_platform(self) -> Platform:
        return cast(Platform, self.platform)

    def get_started_datetime(self) -> datetime:
        return assertTimezone(self.started)

    def get_started_timestamp(self) -> int:
        return dt_to_ts(self.get_started_datetime())


class DiscordPresence(IdMixin):
    """
    A game a Discord user is playing right now, according to their presence. One per game
    and platform, they can play several at the same time.
    Game name and platform are as Discord says (like Oblivionis), mapped when the session ends
    """

    discord_user_id = CharField()
    discord_user_name = CharField()
    game_name = TextField()
    platform = CharField()
    # when the bot first saw them playing it
    started = DateTimeField()
    # the earliest start Discord reported, None if it never said
    discord_started = DateTimeField(null=True)
    # the last time the bot saw them playing it
    last_seen = DateTimeField()

    class Meta:
        indexes = ((("discord_user_id", "game_name", "platform"), True),)

    def get_discord_user_id(self) -> str:
        return cast(str, self.discord_user_id)

    def get_discord_user_name(self) -> str:
        return cast(str, self.discord_user_name)

    def get_game_name(self) -> str:
        return cast(str, self.game_name)

    def get_platform(self) -> str:
        return cast(str, self.platform)

    def get_started(self) -> datetime:
        return assertTimezone(self.started)

    def get_discord_started(self) -> datetime | None:
        if self.discord_started is None:
            return None
        return assertTimezone(self.discord_started)

    def get_last_seen(self) -> datetime:
        return assertTimezone(self.last_seen)


class DiscordHistory(IdMixin):
    timestamp = DateTimeField(default=lambda: now())
    event = TextField()
    user = CharField(null=True)  # Discord user ID if applicable
    message = TextField()


class History(IdMixin):
    timestamp = DateTimeField(default=lambda: now())
    game = ForeignKeyField(Game, backref="history", null=True)
    user = ForeignKeyField(User, backref="history", null=True)
    platform = ForeignKeyField(Platform, backref="history", null=True)
    activity = ForeignKeyField(Activity, backref="history", null=True)
    # who made the change. None when nobody did, eg Oblivionis sync
    actor = ForeignKeyField(User, backref="+", null=True, on_delete="SET NULL")
    message = TextField()

    def get_actor(self) -> User | None:
        return cast(User | None, self.actor)

    def __str__(self) -> str:
        actor = self.get_actor()
        if actor:
            return f"[{js_iso(self.timestamp)}] {actor.get_name()}: {self.message}"  # type: ignore
        return f"[{js_iso(self.timestamp)}] {self.message}"  # type: ignore


class Token(IdMixin):
    created = DateTimeField(default=lambda: now())
    user = ForeignKeyField(User, backref="tokens", on_delete="CASCADE")
    sha256 = CharField(unique=True)

    def get_user(self) -> User:
        return cast(User, self.user)

    def get_created(self) -> datetime:
        return assertTimezone(self.created)

    def get_sha256(self) -> str:
        return cast(str, self.sha256)

    def is_valid(self) -> bool:
        return True  # for now...


async def clean_loop():
    def cleanupDiscordHistory():
        cutoff = now() - timedelta(days=30)
        logger.info(
            f"Cleaning up DiscordHistory entries older than {cutoff.isoformat()}..."
        )
        deleted = DiscordHistory.delete().where(DiscordHistory.timestamp < cutoff).execute()  # type: ignore
        logger.info(f"Deleted {deleted} old entries from DiscordHistory")

    while True:
        logger.info("Cleaning up... 🧹")
        cleanupDiscordHistory()
        logger.info("Cleanup complete! 🧹")
        await asyncio.sleep(3600)  # every hour


def User_or_none(user_id: str | int | None) -> User | None:
    if user_id is None:
        return None
    u = User.get_or_none(User.id == int(user_id))
    if u:
        return cast(User, u)
    return None


def Activity_or_none(activity_id: int, include_hidden=False) -> Activity | None:
    a = Activity.get_or_none(Activity.id == activity_id)
    if a:
        activity = cast(Activity, a)
        if include_hidden or not activity.get_hidden():
            return activity
    return None


def Platform_or_none(platform_id: int | str | None) -> Platform | None:
    if platform_id is None:
        return None
    p = Platform.get_or_none(Platform.id == int(platform_id))
    if p:
        return cast(Platform, p)
    return None


def LiveActivity_or_none(
    id: int | None = None, user: User | None = None
) -> LiveActivity | None:
    if id is not None:
        la = LiveActivity.get_or_none(LiveActivity.id == id)
        if la:
            return cast(LiveActivity, la)
    elif user is not None:
        la = LiveActivity.get_or_none(LiveActivity.user == user)
        if la:
            return cast(LiveActivity, la)
    return None
