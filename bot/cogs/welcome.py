import logging
import os

import discord
from discord import app_commands
from discord.ext import commands

from bot.utils import env_int, staff_role_ids

log = logging.getLogger("atc365.welcome")
ATC365_AVATAR = "https://api.dweeb.faizo.net/api/avatar/78264faac039a6384262c38a6076dcbc5b36649b75f893a37ae21aeee3fee950.png"

WELCOME_MESSAGES = {
    "en": "Welcome to ATC365 {mention}\n\nATC365 is a realistic Roblox ATC server inspired by ICAO phraseology, rules and practices, built to give you an immersive aviation experience.\n\nEnjoy your stay!",
    "nl": "Welkom bij ATC365 {mention}\n\nATC365 is een realistische Roblox ATC-server, geïnspireerd op ICAO-phraseologie, regels en procedures. We willen je een zo realistisch mogelijke luchtvaartervaring bieden.\n\nVeel plezier bij ATC365!",
    "de": "Willkommen bei ATC365 {mention}\n\nATC365 ist ein realistischer Roblox-ATC-Server, inspiriert von ICAO-Sprechfunkverfahren, Regeln und Praktiken. Wir möchten dir ein möglichst realistisches Flugerlebnis bieten.\n\nViel Spaß bei ATC365!",
    "fr": "Bienvenue sur ATC365 {mention}\n\nATC365 est un serveur ATC Roblox réaliste, inspiré de la phraséologie, des règles et des pratiques de l’OACI. Notre objectif est de vous offrir une expérience aéronautique aussi réaliste que possible.\n\nAmusez-vous bien sur ATC365 !",
    "es": "¡Bienvenido a ATC365 {mention}!\n\nATC365 es un servidor ATC de Roblox realista, inspirado en la fraseología, las reglas y las prácticas de la OACI. Nuestro objetivo es ofrecerte una experiencia de aviación lo más realista posible.\n\n¡Disfruta de tu estancia!",
}

COUNTRY_LANGUAGES = {
    "netherlands": "nl", "belgium": "nl",
    "germany": "de",
    "france": "fr",
    "spain": "es",
    "united kingdom": "en", "united states": "en",
    "canada": "en", "australia": "en", "other": "en",
}


def language_for_country(country: str | None) -> str:
    return COUNTRY_LANGUAGES.get((country or "").strip().lower(), "en")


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

    def build_view(self, member: discord.abc.User | None = None, language: str = "en") -> discord.ui.LayoutView:
        view = discord.ui.LayoutView(timeout=None)
        image_url = os.getenv("WELCOME_IMAGE_URL", "").strip() or "https://cdn.discordapp.com/attachments/1584498497359708210/1584580336577421375/4_20261221_114610_0003.png?ex=6b2a8af0&is=6b293970&hm=e30e9e6604a046191b738e123ac1b31ab82602de7572bffd857dda3a96e4734a&"
        if image_url:
            view.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(media=image_url)))
        mention = member.mention if member is not None else ""
        content = WELCOME_MESSAGES.get(language, WELCOME_MESSAGES["en"]).format(mention=mention).replace("  ", " ").strip()
        content = content.replace("\n\n", "\n\n", 1)
        view.add_item(discord.ui.Container(
            discord.ui.TextDisplay(content),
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

    async def send_welcome(self, channel: discord.TextChannel, member: discord.abc.User | None = None, language: str = "en"):
        webhook = await channel.create_webhook(name="ATC365")
        try:
            await webhook.send(
                view=self.build_view(member, language),
                username="ATC365",
                avatar_url=ATC365_AVATAR,
                allowed_mentions=discord.AllowedMentions(roles=False, users=True, everyone=False),
            )
        finally:
            await webhook.delete()

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        # New members receive the welcome only after website verification grants
        # their Verified role, not immediately on joining the Discord server.
        return

    @app_commands.command(name="test_welcome", description="Send a test welcome message in the selected language.")
    @app_commands.describe(language="Choose the language for the test message.")
    @app_commands.choices(language=[
        app_commands.Choice(name="English", value="en"),
        app_commands.Choice(name="Nederlands", value="nl"),
        app_commands.Choice(name="Deutsch", value="de"),
        app_commands.Choice(name="Français", value="fr"),
        app_commands.Choice(name="Español", value="es"),
    ])
    @app_commands.check(staff_role_only)
    async def test_welcome(self, interaction: discord.Interaction, language: app_commands.Choice[str]):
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
            await self.send_welcome(channel, interaction.user, language.value)
        except discord.Forbidden:
            return await interaction.response.send_message(
                "I need Manage Webhooks and Send Messages permissions in the welcome channel.", ephemeral=True
            )
        except discord.HTTPException:
            log.exception("Failed to send test welcome message.")
            return await interaction.response.send_message(
                "Discord returned an error while sending the test message. Check the bot console.", ephemeral=True
            )
        await interaction.response.send_message(
            f"Test welcome message ({language.name}) sent in {channel.mention}.", ephemeral=True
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
