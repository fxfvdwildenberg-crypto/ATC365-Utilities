import logging
from datetime import datetime, timezone

import discord
from discord.ext import commands

log = logging.getLogger("atc365.channel_inventory")


def channel_type(channel: discord.abc.GuildChannel) -> str:
    if isinstance(channel, discord.CategoryChannel):
        return "category"
    if isinstance(channel, discord.TextChannel):
        return "text"
    if isinstance(channel, discord.VoiceChannel):
        return "voice"
    if isinstance(channel, discord.StageChannel):
        return "stage"
    if isinstance(channel, discord.ForumChannel):
        return "forum"
    if isinstance(channel, discord.MediaChannel):
        return "media"
    return type(channel).__name__.replace("Channel", "").lower()


class ChannelInventory(commands.Cog):
    """Keeps a live SQLite inventory of channels visible to the bot."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def sync_guild(self, guild: discord.Guild) -> None:
        now = datetime.now(timezone.utc).isoformat()
        channels = list(guild.channels)
        visible_ids = {channel.id for channel in channels}

        for channel in channels:
            category = getattr(channel, "category", None)
            await self.bot.db.execute(
                """
                INSERT INTO channel_inventory (
                    guild_id, channel_id, channel_name, channel_type,
                    category_id, category_name, position, is_nsfw, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(guild_id, channel_id) DO UPDATE SET
                    channel_name=excluded.channel_name,
                    channel_type=excluded.channel_type,
                    category_id=excluded.category_id,
                    category_name=excluded.category_name,
                    position=excluded.position,
                    is_nsfw=excluded.is_nsfw,
                    updated_at=excluded.updated_at
                """,
                (
                    guild.id,
                    channel.id,
                    channel.name,
                    channel_type(channel),
                    category.id if category else None,
                    category.name if category else None,
                    getattr(channel, "position", 0),
                    bool(getattr(channel, "is_nsfw", lambda: False)()),
                    now,
                ),
            )

        # Remove channels that disappeared or are no longer visible to this bot.
        if visible_ids:
            placeholders = ",".join("?" for _ in visible_ids)
            await self.bot.db.execute(
                f"DELETE FROM channel_inventory WHERE guild_id=? AND channel_id NOT IN ({placeholders})",
                (guild.id, *visible_ids),
            )
        else:
            await self.bot.db.execute(
                "DELETE FROM channel_inventory WHERE guild_id=?",
                (guild.id,),
            )

        log.info("Channel inventory synced for %s (%s): %s channels", guild.name, guild.id, len(channels))

    @commands.Cog.listener()
    async def on_ready(self):
        for guild in self.bot.guilds:
            try:
                await self.sync_guild(guild)
            except Exception:
                log.exception("Could not sync channel inventory for guild %s", guild.id)

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel):
        await self.sync_guild(channel.guild)

    @commands.Cog.listener()
    async def on_guild_channel_update(
        self,
        before: discord.abc.GuildChannel,
        after: discord.abc.GuildChannel,
    ):
        # A category rename also changes the category label stored for its children.
        await self.sync_guild(after.guild)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        await self.bot.db.execute(
            "DELETE FROM channel_inventory WHERE guild_id=? AND channel_id=?",
            (channel.guild.id, channel.id),
        )
        await self.sync_guild(channel.guild)


async def setup(bot: commands.Bot):
    await bot.add_cog(ChannelInventory(bot))
