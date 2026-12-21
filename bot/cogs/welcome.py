import logging
import os

import discord
from discord import app_commands
from discord.ext import commands

from bot.utils import env_int, staff_role_ids

log = logging.getLogger("atc365.welcome")
ATC365_AVATAR = "https://api.dweeb.faizo.net/api/avatar/78264faac039a6384262c38a6076dcbc5b36649b75f893a37ae21aeee3fee950.png"
WELCOME_CONTENT = (
    "Welcome to ATC365 <@&1538417983838494731>\n\n"
    "ATC365 Is the most realistic Roblox ATC server by studying ICAO phraseology, rules and practices to give you the most realistic experience!\n\n"
    "Enjoy your stay!"
)


async def staff_role_only(interaction: discord.Interaction) -> bool:
    if interaction.guild and interaction.guild.owner_id == interaction.user.id:
        return True
    allowed_role_ids = set(staff_role_ids())
    return isinstance(interaction.user, discord.Member) and any(
        role.id in allowed_role_ids for role in interaction.user.roles
    )


class Welcome(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def build_view(self, member: discord.abc.User | None = None) -> discord.ui.LayoutView:
        view = discord.ui.LayoutView(timeout=None)
        image_url = os.getenv("WELCOME_IMAGE_URL", "").strip() or "https://cdn.discordapp.com/attachments/1584498497359708210/1584580336577421375/4_20261221_114610_0003.png?ex=6b2a8af0&is=6b293970&hm=e30e9e6604a046191b738e123ac1b31ab82602de7572bffd857dda3a96e4734a&"
        if image_url:
            view.add_item(
                discord.ui.MediaGallery(
                    discord.MediaGalleryItem(media=image_url)
                )
            )
        welcome_content = WELCOME_CONTENT
        if member is not None:
            welcome_content = welcome_content.replace(
                "Welcome to ATC365 ", f"Welcome to ATC365 {member.mention} ", 1
            )
        view.add_item(discord.ui.Container(
            discord.ui.TextDisplay(welcome_content),
            accent_colour=12223744,
        ))
        return view

    async def get_welcome_channel(self, guild: discord.Guild):
        channel_id = env_int("WELCOME_CHANNEL_ID")
        if not channel_id:
            log.error("WELCOME_CHANNEL_ID is missing or invalid.")
            return None
        channel = guild.get_channel(channel_id)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(channel_id)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                log.exception("Could not fetch welcome channel %s.", channel_id)
                return None
        if not isinstance(channel, discord.TextChannel) or channel.guild.id != guild.id:
            log.error("WELCOME_CHANNEL_ID %s is not a text channel in guild %s.", channel_id, guild.id)
            return None
        return channel

    async def send_welcome(self, channel: discord.TextChannel, member: discord.abc.User | None = None):
        webhook = await channel.create_webhook(name="ATC365")
        try:
            await webhook.send(
                view=self.build_view(member),
                username="ATC365",
                avatar_url=ATC365_AVATAR,
                allowed_mentions=discord.AllowedMentions(roles=False, users=True, everyone=False),
            )
        finally:
            await webhook.delete()

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        channel = await self.get_welcome_channel(member.guild)
        if channel is None:
            return
        try:
            await self.send_welcome(channel, member)
            log.info("Sent welcome message for %s (%s) in %s.", member, member.id, channel.id)
        except discord.Forbidden:
            log.error("Bot needs Manage Webhooks and Send Messages in welcome channel %s.", channel.id)
        except discord.HTTPException:
            log.exception("Failed to send welcome message in channel %s.", channel.id)

    @app_commands.command(name="test_welcome", description="Send a test welcome message in the welcome channel.")
    @app_commands.check(staff_role_only)
    async def test_welcome(self, interaction: discord.Interaction):
        if interaction.guild is None:
            return await interaction.response.send_message(
                "This command can only be used inside the ATC365 server.", ephemeral=True
            )
        channel = await self.get_welcome_channel(interaction.guild)
        if channel is None:
            return await interaction.response.send_message(
                "I could not find the configured welcome channel. Check WELCOME_CHANNEL_ID in the .env file.",
                ephemeral=True,
            )
        try:
            await self.send_welcome(channel, interaction.user)
        except discord.Forbidden:
            return await interaction.response.send_message(
                "I need Manage Webhooks and Send Messages permissions in the welcome channel.",
                ephemeral=True,
            )
        except discord.HTTPException:
            log.exception("Failed to send test welcome message.")
            return await interaction.response.send_message(
                "Discord returned an error while sending the test message. Check the bot console.",
                ephemeral=True,
            )
        await interaction.response.send_message(
            f"Test welcome message sent in {channel.mention}.", ephemeral=True
        )

    async def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CheckFailure):
            message = "You need an ATC365 staff role to use this command."
            if interaction.response.is_done():
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(Welcome(bot))
