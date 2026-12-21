import os
import discord
from discord.ext import commands
from bot.utils import env_int

class Welcome(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        channel_id = env_int("WELCOME_CHANNEL_ID")
        channel = member.guild.get_channel(channel_id) if channel_id else None
        if not isinstance(channel, discord.TextChannel):
            return
        message = os.getenv(
            "WELCOME_MESSAGE",
            "Welcome to **{server}**, {user}! You are member **#{member_count}**. Please read the server rules and enjoy your time at ATC365."
        ).format(server=member.guild.name, user=member.mention, member_count=member.guild.member_count)
        await channel.send(message)

async def setup(bot):
    await bot.add_cog(Welcome(bot))
