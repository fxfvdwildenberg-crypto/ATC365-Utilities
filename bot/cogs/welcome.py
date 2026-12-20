import os

import discord
from discord.ext import commands

from bot.utils import env_int


class Welcome(commands.Cog):
    """Sends the ATC365 Components V2 welcome message when a member joins."""

    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        channel_id = env_int("WELCOME_CHANNEL_ID")
        channel = member.guild.get_channel(channel_id) if channel_id else None
        if not isinstance(channel, discord.TextChannel):
            return

        # The mention displays the member's current server name and pings them.
        welcome_text = (
            f"*{member.mention}*\n"
            "**Welcome to ATC365!**\n"
            "> PTFS without limits. From takeoff to landing, we bring pilots "
            "and controllers together to create an unforgettable aviation experience.\n"
            "\n"
            "> **We hope you enjoy ATC365!**\n"
            "> -# **Smooth Operations**"
        )

        view = discord.ui.LayoutView(timeout=None)
        view.add_item(
            discord.ui.MediaGallery(
                discord.MediaGalleryItem(url=member.display_avatar.url)
            )
        )
        view.add_item(
            discord.ui.Container(
                discord.ui.TextDisplay(welcome_text),
                discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.large),
                accent_colour=None,
            )
        )

        await channel.send(view=view)


async def setup(bot):
    await bot.add_cog(Welcome(bot))
