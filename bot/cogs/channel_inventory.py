import logging
import os
from datetime import datetime, timezone

import aiohttp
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
    """Publishes a read-only channel-name inventory to the private ATC365 Supabase table."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.http: aiohttp.ClientSession | None = None

    async def cog_load(self):
        self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))

    async def cog_unload(self):
        if self.http and not self.http.closed:
            await self.http.close()

    async def sync_guild(self, guild: discord.Guild) -> None:
        now = datetime.now(timezone.utc).isoformat()
        channels = []
        visible_ids = set()

        for channel in guild.channels:
            visible_ids.add(channel.id)
            category = getattr(channel, "category", None)
            channels.append({
                "id": str(channel.id),
                "name": channel.name,
                "type": channel_type(channel),
                "category_id": str(category.id) if category else None,
                "category_name": category.name if category else None,
                "position": getattr(channel, "position", 0),
                "nsfw": bool(getattr(channel, "is_nsfw", lambda: False)()),
            })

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
                    guild.id, channel.id, channel.name, channel_type(channel),
                    category.id if category else None,
                    category.name if category else None,
                    getattr(channel, "position", 0),
                    bool(getattr(channel, "is_nsfw", lambda: False)()),
                    now,
                ),
            )

        if visible_ids:
            placeholders = ",".join("?" for _ in visible_ids)
            await self.bot.db.execute(
                f"DELETE FROM channel_inventory WHERE guild_id=? AND channel_id NOT IN ({placeholders})",
                (guild.id, *visible_ids),
            )
        else:
            await self.bot.db.execute("DELETE FROM channel_inventory WHERE guild_id=?", (guild.id,))

        # Publish only channel metadata. No messages, member data, or message history are collected.
        base_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        if not base_url or not service_key:
            log.warning("Channel inventory is local only: SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY is missing.")
            return

        if self.http is None or self.http.closed:
            self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))

        endpoint = f"{base_url}/rest/v1/atc365_channel_inventory?on_conflict=guild_id"
        headers = {
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=minimal",
        }
        payload = {
            "guild_id": str(guild.id),
            "guild_name": guild.name,
            "channels": channels,
            "channel_count": len(channels),
            "updated_at": now,
        }
        async with self.http.post(endpoint, json=payload, headers=headers) as response:
            if response.status not in (200, 201, 204):
                detail = (await response.text())[:500]
                log.error("Supabase channel inventory sync failed (HTTP %s): %s", response.status, detail)
                return

        log.info(
            "Channel inventory synced for %s (%s): %s visible channels",
            guild.name, guild.id, len(channels),
        )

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
