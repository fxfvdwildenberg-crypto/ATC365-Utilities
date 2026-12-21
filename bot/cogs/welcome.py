import logging
import os

import discord
from discord.ext import commands

from bot.utils import env_int

log = logging.getLogger("atc365.welcome")


class Welcome(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        channel_id = env_int("WELCOME_CHANNEL_ID")
        if not channel_id:
            log.error("WELCOME_CHANNEL_ID is missing or invalid; welcome message not sent.")
            return

        channel = member.guild.get_channel(channel_id)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(channel_id)
            except discord.NotFound:
                log.error("Welcome channel %s was not found.", channel_id)
                return
            except discord.Forbidden:
                log.error("Bot cannot access welcome channel %s.", channel_id)
                return
            except discord.HTTPException:
                log.exception("Could not fetch welcome channel %s.", channel_id)
                return

        if not isinstance(channel, discord.TextChannel) or channel.guild.id != member.guild.id:
            log.error("WELCOME_CHANNEL_ID %s is not a text channel in guild %s.", channel_id, member.guild.id)
            return

        template = os.getenv(
            "WELCOME_MESSAGE",
            "Welcome to **{server}**, {user}! You are member **#{member_count}**. Please read the server rules and enjoy your time at ATC365."
        )
        message = template.format(
            server=member.guild.name,
            user=member.mention,
            member_count=member.guild.member_count or "unknown",
        )

        try:
            await channel.send(message)
            log.info("Sent welcome message for %s (%s) in %s.", member, member.id, channel.id)
        except discord.Forbidden:
            log.error("Bot lacks permission to send messages in welcome channel %s.", channel.id)
        except discord.HTTPException:
            log.exception("Failed to send welcome message in channel %s.", channel.id)


async def setup(bot):
    await bot.add_cog(Welcome(bot))
