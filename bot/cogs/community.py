import random
import time
import discord
from discord import app_commands
from discord.ext import commands, tasks
from bot.utils import atc_embed, env_int

class GiveawayJoinButton(discord.ui.Button):
    def __init__(self, bot):
        super().__init__(label="Enter giveaway", style=discord.ButtonStyle.success, custom_id="atc365:giveaway:join")
        self.bot = bot

    async def callback(self, interaction: discord.Interaction):
        row = await self.bot.db.fetchone("SELECT ended FROM giveaways WHERE message_id=?", (interaction.message.id,))
        if not row or row["ended"]:
            return await interaction.response.send_message("This giveaway has ended.", ephemeral=True)
        await self.bot.db.execute("INSERT OR IGNORE INTO giveaway_entries(message_id,user_id) VALUES(?,?)", (interaction.message.id, interaction.user.id))
        await interaction.response.send_message("You're entered. Good luck.", ephemeral=True)

class GiveawayJoinView(discord.ui.LayoutView):
    def __init__(self, bot, details=""):
        super().__init__(timeout=None)
        self.add_item(discord.ui.Container(
            discord.ui.TextDisplay(f"**ATC365 | Giveaway**\\n{details}"),
            discord.ui.ActionRow(GiveawayJoinButton(bot)),
            accent_colour=None,
        ))

class EventAttendButton(discord.ui.Button):
    def __init__(self, bot):
        super().__init__(label="Attend", style=discord.ButtonStyle.primary, custom_id="atc365:event:attend")
        self.bot = bot

    async def callback(self, interaction: discord.Interaction):
        row = await self.bot.db.fetchone("SELECT message_id FROM events WHERE message_id=?", (interaction.message.id,))
        if not row:
            return await interaction.response.send_message("This event is no longer tracked.", ephemeral=True)
        await self.bot.db.execute("INSERT OR IGNORE INTO event_attendees(message_id,user_id) VALUES(?,?)", (interaction.message.id, interaction.user.id))
        await interaction.response.send_message("You're marked as attending. I'll remind you before the event.", ephemeral=True)

class EventAttendView(discord.ui.LayoutView):
    def __init__(self, bot, details=""):
        super().__init__(timeout=None)
        self.add_item(discord.ui.Container(
            discord.ui.TextDisplay(f"**ATC365 | Upcoming event**\\n{details}"),
            discord.ui.ActionRow(EventAttendButton(bot)),
            accent_colour=None,
        ))

class Community(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.giveaway_loop.start()
        self.event_loop.start()

    def cog_unload(self):
        self.giveaway_loop.cancel()
        self.event_loop.cancel()

    @app_commands.command(name="giveaway", description="Start a giveaway.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def giveaway(self, interaction: discord.Interaction, prize: str, duration_minutes: app_commands.Range[int, 1, 10080], winners: app_commands.Range[int, 1, 20] = 1):
        ends = time.time() + duration_minutes * 60
        details = f"**Prize:** {prize}\\n**Winners:** {winners}\\n**Ends:** <t:{int(ends)}:R>\\nUse the button below to enter."
        await interaction.response.send_message(view=GiveawayJoinView(self.bot, details))
        msg = await interaction.original_response()
        await self.bot.db.execute("INSERT INTO giveaways(message_id,guild_id,channel_id,prize,ends_at,winners) VALUES(?,?,?,?,?,?)", (msg.id, interaction.guild_id, interaction.channel_id, prize, ends, winners))

    @tasks.loop(seconds=15)
    async def giveaway_loop(self):
        rows = await self.bot.db.fetchall("SELECT * FROM giveaways WHERE ended=0 AND ends_at<=?", (time.time(),))
        for row in rows:
            channel = self.bot.get_channel(row["channel_id"])
            entries = await self.bot.db.fetchall("SELECT user_id FROM giveaway_entries WHERE message_id=?", (row["message_id"],))
            pool = [r["user_id"] for r in entries]
            winners = random.sample(pool, min(len(pool), row["winners"])) if pool else []
            if channel:
                try:
                    msg = await channel.fetch_message(row["message_id"])
                    await msg.edit(view=None)
                    await channel.send("Giveaway ended. " + (", ".join(f"<@{u}>" for u in winners) if winners else "No valid entries.") + f"\\n**Prize:** {row['prize']}")
                except discord.HTTPException:
                    pass
            await self.bot.db.execute("UPDATE giveaways SET ended=1 WHERE message_id=?", (row["message_id"],))

    @giveaway_loop.before_loop
    async def before_giveaway(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="event_announce", description="Announce an event and let members opt in for a reminder.")
    @app_commands.checks.has_permissions(manage_events=True)
    async def event_announce(self, interaction: discord.Interaction, title: str, starts_in_minutes: app_commands.Range[int, 1, 43200], reminder_minutes: app_commands.Range[int, 1, 1440] = 15):
        starts = time.time() + starts_in_minutes * 60
        details = f"**{title}**\\nStarts <t:{int(starts)}:F> (<t:{int(starts)}:R>).\\nSelect Attend to receive a reminder {reminder_minutes} minutes before it starts."
        await interaction.response.send_message(view=EventAttendView(self.bot, details))
        msg = await interaction.original_response()
        await self.bot.db.execute("INSERT INTO events(message_id,guild_id,channel_id,title,starts_at,reminder_minutes) VALUES(?,?,?,?,?,?)", (msg.id, interaction.guild_id, interaction.channel_id, title, starts, reminder_minutes))

    @tasks.loop(seconds=30)
    async def event_loop(self):
        now = time.time()
        rows = await self.bot.db.fetchall("SELECT * FROM events WHERE starts_at - reminder_minutes * 60 <= ? AND starts_at > ?", (now, now))
        for event in rows:
            attendees = await self.bot.db.fetchall("SELECT user_id FROM event_attendees WHERE message_id=? AND reminded=0", (event["message_id"],))
            for attendee in attendees:
                user = self.bot.get_user(attendee["user_id"])
                if user:
                    try:
                        await user.send(f"Reminder: **{event['title']}** starts in about {event['reminder_minutes']} minutes.")
                    except discord.Forbidden:
                        pass
                await self.bot.db.execute("UPDATE event_attendees SET reminded=1 WHERE message_id=? AND user_id=?", (event["message_id"], attendee["user_id"]))

    @event_loop.before_loop
    async def before_event(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="session_announce", description="Announce an ATC365 session.")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def session_announce(self, interaction: discord.Interaction, session_type: str, location: str, details: str = "Join the server and follow staff instructions."):
        await interaction.response.send_message(view=atc_embed("Session announcement", f"**Session:** {session_type}\\n**Location:** {location}\\n\\n{details}"))

    @app_commands.command(name="dnd", description="Toggle your Do Not Disturb staff role.")
    async def dnd(self, interaction: discord.Interaction):
        role_id = env_int("DND_ROLE_ID")
        role = interaction.guild.get_role(role_id) if role_id else None
        if not role:
            return await interaction.response.send_message("DND_ROLE_ID is not configured.", ephemeral=True)
        if role in interaction.user.roles:
            await interaction.user.remove_roles(role, reason="ATC365 DND toggle")
            text = "Do Not Disturb disabled."
        else:
            await interaction.user.add_roles(role, reason="ATC365 DND toggle")
            text = "Do Not Disturb enabled."
        await interaction.response.send_message(text, ephemeral=True)

async def setup(bot):
    await bot.add_cog(Community(bot))
