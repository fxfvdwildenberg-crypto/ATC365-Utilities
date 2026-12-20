import discord
from discord.ext import commands
from bot.utils import env_int

class Welcome(commands.Cog):
    """Sends a welcome message when a new member joins the server."""

    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        channel_id = env_int("WELCOME_CHANNEL_ID")
        channel = member.guild.get_channel(channel_id) if channel_id else None
        if not isinstance(channel, discord.TextChannel):
            return

        template = __import__("os").getenv(
            "WELCOME_MESSAGE",
            "Welcome to **{server}**, {user}! You are member **#{member_count}**. Please read the server rules and enjoy your time at ATC365."
        )
        message = template.format(
            user=member.mention,
            username=discord.utils.escape_markdown(member.name),
            server=discord.utils.escape_markdown(member.guild.name),
            member_count=member.guild.member_count or "?"
        )
        embed = discord.Embed(
            title="Welcome to ATC365!",
            description=message,
            color=discord.Color.gold()
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"ATC365 • Member {member.guild.member_count or '?'}")
        await channel.send(embed=embed)

async def setup(bot):
    await bot.add_cog(Welcome(bot))
