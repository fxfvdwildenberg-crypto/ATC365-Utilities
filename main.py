import asyncio
import logging
import os

import discord
from discord.ext import commands
from dotenv import load_dotenv

from bot.database import Database

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("atc365")

INTENTS = discord.Intents.default()
INTENTS.members = True
INTENTS.message_content = True
INTENTS.guilds = True
INTENTS.messages = True

EXTENSIONS = [
    "bot.cogs.moderation",
    "bot.cogs.tickets",
    "bot.cogs.community",
    "bot.cogs.staff",
    "bot.cogs.counting",
    "bot.cogs.welcome",
    "bot.cogs.roblox_verification",
    "bot.cogs.channel_inventory",
]


class ATC365Bot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=os.getenv("BOT_PREFIX", "!"), intents=INTENTS)
        self.db = Database("atc365.sqlite3")

    async def setup_hook(self):
        await self.db.connect()
        for ext in EXTENSIONS:
            await self.load_extension(ext)

        # Sync once on startup by default so slash commands become available.
        # Set SYNC_COMMANDS=false in .env to disable syncing on later restarts.
        sync_commands = os.getenv("SYNC_COMMANDS", "true").strip().lower() in {
            "1", "true", "yes", "on"
        }
        if sync_commands:
            guild_id = os.getenv("GUILD_ID", "").strip()
            if guild_id.isdigit():
                guild = discord.Object(id=int(guild_id))
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
                log.info("Synced commands to test guild %s", guild_id)
            else:
                await self.tree.sync()
                log.info("Synced global application commands")
        else:
            log.info("Skipped application-command sync (SYNC_COMMANDS is disabled)")

        self.add_view_persistent_views()

    def add_view_persistent_views(self):
        from bot.cogs.tickets import TicketPanelView, ReportPanelView, TicketControlsView, KeepTicketOpenView
        from bot.cogs.community import GiveawayJoinView, EventAttendView
        self.add_view(TicketPanelView(self))
        self.add_view(ReportPanelView(self))
        self.add_view(TicketControlsView(self))
        self.add_view(KeepTicketOpenView(self))
        self.add_view(GiveawayJoinView(self))
        self.add_view(EventAttendView(self))

    async def close(self):
        await self.db.close()
        await super().close()


bot = ATC365Bot()


@bot.event
async def on_ready():
    log.info("Logged in as %s (%s)", bot.user, bot.user.id if bot.user else "unknown")


async def main():
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if not token or token == "PUT_YOUR_BOT_TOKEN_HERE":
        raise RuntimeError("Set DISCORD_TOKEN in your .env file.")
    async with bot:
        # discord.py handles reconnect backoff internally; do not wrap this
        # in a tight custom retry loop.
        await bot.start(token, reconnect=True)


if __name__ == "__main__":
    asyncio.run(main())
