import re
import html
import os
import time
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands, tasks

from bot.utils import atc_embed, env_int, is_staff, staff_role_ids

TRANSCRIPT_DIR = Path("transcripts")


class TicketIntakeModal(discord.ui.Modal):
    def __init__(self, bot, ticket_type: str):
        super().__init__(title="General Support" if ticket_type == "General Support" else "Partnership Request")
        self.bot = bot
        self.ticket_type = ticket_type
        self.inputs = []

        questions = (
            [("question", "What is your question?", 1000)]
            if ticket_type == "General Support"
            else [
                ("server_name", "What is your server name?", 100),
                ("member_count", "How many members (excluding bots)?", 100),
                ("server_link", "Please send a PERMANENT server link", 300),
                ("why_partner", "Why would you like to partner?", 1000),
                ("benefit", "How would this benefit both servers?", 1000),
            ]
        )
        for custom_id, label, max_length in questions:
            field = discord.ui.TextInput(
                label=label,
                custom_id=custom_id,
                style=discord.TextStyle.paragraph if max_length > 300 else discord.TextStyle.short,
                max_length=max_length,
                required=True,
            )
            self.inputs.append(field)
            self.add_item(field)

    async def on_submit(self, interaction: discord.Interaction):
        answers = [(field.label, field.value.strip()) for field in self.inputs]
        if any(not value for _, value in answers):
            return await interaction.response.send_message(
                "Please complete every field before submitting.", ephemeral=True
            )
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            await create_ticket(self.bot, interaction, self.ticket_type, answers)
        except Exception:
            import logging
            logging.getLogger("atc365.tickets").exception("Ticket creation failed")
            await interaction.followup.send(
                "I couldn't create your ticket. Please contact ATC365 staff.", ephemeral=True
            )


class ReportIntakeModal(discord.ui.Modal, title="Report someone"):
    reported_username = discord.ui.TextInput(
        label="Username of the person",
        placeholder="Enter their Discord or Roblox username",
        max_length=100,
        required=True,
    )
    what_happened = discord.ui.TextInput(
        label="What did they do?",
        placeholder="Describe what happened and when",
        style=discord.TextStyle.paragraph,
        max_length=1500,
        required=True,
    )
    proof_link = discord.ui.TextInput(
        label="Proof link (optional)",
        placeholder="Paste an image or video link, if available",
        max_length=500,
        required=False,
    )

    def __init__(self, bot):
        super().__init__()
        self.bot = bot

    async def on_submit(self, interaction: discord.Interaction):
        username = self.reported_username.value.strip()
        description = self.what_happened.value.strip()
        if not username or not description:
            return await interaction.response.send_message(
                "Please enter the username and describe what happened.", ephemeral=True
            )
        answers = [
            ("Reported username", username),
            ("What happened", description),
        ]
        if self.proof_link.value.strip():
            answers.append(("Proof link", self.proof_link.value.strip()))
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            await create_ticket(
                self.bot, interaction, "Report", answers,
                reported_username=username,
            )
        except Exception:
            import logging
            logging.getLogger("atc365.tickets").exception("Report ticket creation failed")
            await interaction.followup.send(
                "I couldn't create your report. Please contact ATC365 staff.", ephemeral=True
            )


class ReportOpenButton(discord.ui.Button):
    def __init__(self, bot):
        super().__init__(
            label="Report",
            style=discord.ButtonStyle.danger,
            custom_id="atc365:ticket:report",
        )
        self.bot = bot

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(ReportIntakeModal(self.bot))


class TicketOpenButton(discord.ui.Button):
    def __init__(self, bot, ticket_type: str, label: str, custom_id: str):
        super().__init__(
            label=label,
            style=discord.ButtonStyle.success,
            custom_id=custom_id,
        )
        self.bot = bot
        self.ticket_type = ticket_type

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(TicketIntakeModal(self.bot, self.ticket_type))


class TicketPanelView(discord.ui.LayoutView):
    """ATC365 Components V2 support panel."""

    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot

        image_url = os.getenv("TICKET_PANEL_IMAGE_URL", "").strip()
        if image_url:
            self.add_item(
                discord.ui.MediaGallery(
                    discord.MediaGalleryItem(media=image_url)
                )
            )

        self.add_item(
            discord.ui.Container(
                discord.ui.TextDisplay(
                    "**Support**\n"
                    "> Welcome to ATC365 Support. For any questions or partnership requests, "
                    "feel free to contact us through our support system.\n\n"
                    "> We kindly ask that you maintain communication when submitting tickets. "
                    "We understand responses may take some time, please ensure you follow up "
                    "within a reasonable period.\n\n"
                    "> Any tickets left inactive for 24 hours "
                    "will be automatically closed."
                ),
                discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.large),
                discord.ui.Section(
                    discord.ui.TextDisplay(
                        "**General Support:**\n"
                        "> *Open this ticket for any questions and/or concerns you may have "
                        "about the server that a staff member would be able to assist you with.*"
                    ),
                    accessory=TicketOpenButton(
                        self.bot, "General Support", "Support Ticket", "atc365:ticket:support"
                    ),
                ),
                discord.ui.Section(
                    discord.ui.TextDisplay(
                        "**Partner Support:**\n"
                        "> *Open this ticket to request a partnership with our server. Your "
                        "server must follow all requirements, and follow Discord and Roblox "
                        "TOS and a drama free community.*"
                    ),
                    accessory=TicketOpenButton(
                        self.bot, "Partnership", "Partnership Ticket", "atc365:ticket:partnership"
                    ),
                ),

            )
        )


class ReportPanelView(discord.ui.LayoutView):
    def __init__(self, bot):
        super().__init__(timeout=None)
        image_url = os.getenv("REPORT_PANEL_IMAGE_URL", "").strip() or "https://cdn.discordapp.com/attachments/1584498497359708210/1584580313214877716/about_us_20261221_144125_0000.png?ex=6b2a8aea&is=6b29396a&hm=015a592d235029a64a4524c65afef27c5e71849097bad4d53f81473c6fecc29f&"
        if image_url:
            self.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(media=image_url)))
        self.add_item(discord.ui.Container(
            discord.ui.TextDisplay("**Reports**\n"),
            discord.ui.Section(
                discord.ui.TextDisplay(
                    "> Report someone for doing something in game, for example: Trolling, hacking or something else"
                ),
                accessory=ReportOpenButton(bot),
            ),
            discord.ui.TextDisplay("-# Misusing the reports feature will result in a warning"),
            accent_colour=16711680,
        ))


async def create_ticket(bot, interaction: discord.Interaction, ticket_type: str, answers, reported_username: str = ""):
    if interaction.guild is None:
        return await interaction.followup.send(
            "Tickets can only be opened inside the ATC365 server.", ephemeral=True
        )

    env_name = (
        "TICKET_PARTNERSHIP_CATEGORY_ID"
        if ticket_type == "Partnership"
        else "TICKET_REPORT_CATEGORY_ID"
        if ticket_type == "Report"
        else "TICKET_SUPPORT_CATEGORY_ID"
    )
    category_id = env_int(env_name)
    category = interaction.guild.get_channel(category_id) if category_id else None

    overwrites = {
        interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
        interaction.user: discord.PermissionOverwrite(
            view_channel=True, send_messages=True, read_message_history=True
        ),
    }
    bot_member = interaction.guild.me
    if bot_member:
        overwrites[bot_member] = discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            manage_channels=True,
            read_message_history=True,
        )

    staff_roles = []
    for role_id in staff_role_ids():
        role = interaction.guild.get_role(role_id)
        if role:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True
            )
            staff_roles.append(role)

    username = re.sub(
        r"[^a-z0-9-]", "", interaction.user.name.lower().replace(" ", "-")
    ).strip("-")[:35] or str(interaction.user.id)
    if ticket_type == "Partnership":
        prefix = "partnership"
        ticket_name = f"{prefix}-{username}"
    elif ticket_type == "Report":
        prefix = "report"
        target_slug = re.sub(r"[^a-z0-9-]", "-", reported_username.lower()).strip("-")[:45]
        ticket_name = f"report-{target_slug or 'user'}"
    else:
        prefix = "support"
        ticket_name = f"{prefix}-{username}"
    channel = await interaction.guild.create_text_channel(
        ticket_name[:100],
        category=category if isinstance(category, discord.CategoryChannel) else None,
        overwrites=overwrites,
        topic=f"ATC365 ticket | opener={interaction.user.id} | type={ticket_type}",
    )

    await bot.db.execute(
        "INSERT INTO tickets(channel_id,guild_id,opener_id,ticket_type) VALUES(?,?,?,?)",
        (channel.id, interaction.guild_id, interaction.user.id, ticket_type),
    )

    staff_ping = " ".join(role.mention for role in staff_roles)
    first_text = (
        f"**Hello {interaction.user.mention}**\n"
        "> You have opened a ticket.\n"
        "> Please wait till support contacts you."
    )
    if staff_ping:
        first_text += f"\n\n{staff_ping}"

    opening_view = discord.ui.LayoutView(timeout=None)
    image_url = os.getenv("TICKET_OPEN_IMAGE_URL", "").strip()
    if image_url:
        opening_view.add_item(
            discord.ui.MediaGallery(discord.MediaGalleryItem(media=image_url))
        )
    opening_view.add_item(
        discord.ui.Container(
            discord.ui.TextDisplay(first_text),
            accent_colour=None,
        )
    )
    reason_text = "\n\n".join(
        f"**{discord.utils.escape_markdown(label)}**\n{discord.utils.escape_markdown(value)}"
        for label, value in answers
    )
    opening_view.add_item(
        discord.ui.Container(
            discord.ui.TextDisplay(reason_text),
            accent_colour=None,
        )
    )
    await channel.send(
        view=opening_view,
        allowed_mentions=discord.AllowedMentions(
            roles=staff_roles, users=[interaction.user], everyone=False
        ),
    )
    await channel.send(view=TicketControlsView(bot))
    if ticket_type == "Report":
        await channel.send(
            "Please upload your screenshot or photo evidence directly in this ticket. "
            "You can attach an image to your next message. Keep the original evidence unedited where possible."
        )
    await interaction.followup.send(
        f"Your ticket has been created: {channel.mention}", ephemeral=True
    )


class TicketControlsView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(label="Claim", style=discord.ButtonStyle.success, custom_id="atc365:ticket:claim")
    async def claim(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            return await interaction.response.send_message(
                "Only ATC365 staff can claim tickets.", ephemeral=True
            )
        await interaction.response.defer(ephemeral=True, thinking=True)
        row = await self.bot.db.fetchone(
            "SELECT * FROM tickets WHERE channel_id=? AND status='open'",
            (interaction.channel_id,),
        )
        if not row:
            return await interaction.followup.send(
                "This ticket is not open.", ephemeral=True
            )
        await self.bot.db.execute(
            "UPDATE tickets SET claimed_by=? WHERE channel_id=?",
            (interaction.user.id, interaction.channel_id),
        )
        saved = await self.bot.db.fetchone(
            "SELECT greeting FROM staff_greetings WHERE user_id=?",
            (interaction.user.id,),
        )
        greeting = (
            saved["greeting"]
            if saved
            else f"Hello! I'm {interaction.user.mention}, and I'll be helping you with this ticket."
        )
        greeting_text = greeting.replace("{user}", interaction.user.mention)
        try:
            webhook = await interaction.channel.create_webhook(name="ATC365 Ticket Greeting")
            try:
                await webhook.send(
                    content=greeting_text,
                    username=interaction.user.display_name,
                    avatar_url=interaction.user.display_avatar.url,
                )
            finally:
                await webhook.delete()
        except discord.Forbidden:
            await interaction.channel.send(
                f"**{interaction.user.display_name}**\n{greeting_text}"
            )
        await interaction.followup.send("Ticket claimed.", ephemeral=True)

    @discord.ui.button(label="Close", style=discord.ButtonStyle.danger, custom_id="atc365:ticket:close")
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            return await interaction.response.send_message(
                "Only staff can close tickets.", ephemeral=True
            )
        await interaction.response.send_modal(CloseTicketModal(self.bot))

    @discord.ui.button(label="Reopen", style=discord.ButtonStyle.primary, custom_id="atc365:ticket:reopen")
    async def reopen(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            return await interaction.response.send_message(
                "Only staff can reopen tickets.", ephemeral=True
            )
        await interaction.response.defer(ephemeral=True, thinking=True)
        row = await self.bot.db.fetchone(
            "SELECT * FROM tickets WHERE channel_id=?", (interaction.channel_id,)
        )
        if not row or row["status"] != "closed":
            return await interaction.followup.send(
                "This ticket is not closed.", ephemeral=True
            )
        await interaction.channel.set_permissions(
            interaction.guild.default_role, view_channel=False
        )
        opener = interaction.guild.get_member(row["opener_id"])
        if opener:
            await interaction.channel.set_permissions(
                opener,
                view_channel=True,
                send_messages=True,
                read_message_history=True,
            )
        await self.bot.db.execute(
            "UPDATE tickets SET status='open' WHERE channel_id=?",
            (interaction.channel_id,),
        )
        await interaction.followup.send("Ticket reopened.", ephemeral=True)


class KeepTicketOpenView(discord.ui.LayoutView):
    def __init__(self, bot, reason=""):
        super().__init__(timeout=None)
        self.bot = bot
        self.add_item(discord.ui.Container(
            discord.ui.TextDisplay(
                "**Ticket closure requested**\n"
                f"Staff has requested to close this ticket. Reason: {reason}\n\n"
                "Reply in this ticket or select **Keep open** within 24 hours. "
                "If there is no response, the ticket will automatically close."
            ),
            discord.ui.ActionRow(
                KeepTicketOpenButton(bot),
                CloseTicketNowButton(bot),
            ),
            accent_colour=None,
        ))


class CloseTicketNowButton(discord.ui.Button):
    def __init__(self, bot):
        super().__init__(
            label="Close",
            style=discord.ButtonStyle.danger,
            custom_id="atc365:ticket:close_now",
        )
        self.bot = bot

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        row = await self.bot.db.fetchone(
            "SELECT opener_id, status FROM tickets WHERE channel_id=?",
            (interaction.channel_id,),
        )
        if not row or row["status"] != "open":
            return await interaction.followup.send(
                "This ticket is no longer open.", ephemeral=True
            )
        if interaction.user.id != row["opener_id"] and not is_staff(interaction.user):
            return await interaction.response.send_message(
                "Only the ticket requester or staff can close this ticket.", ephemeral=True
            )

        await interaction.followup.send(
            "This ticket is being closed. A transcript has been saved.", ephemeral=True
        )
        await self.bot.db.execute(
            "UPDATE tickets SET status='closed', pending_close_at=NULL WHERE channel_id=?",
            (interaction.channel_id,),
        )
        await make_transcript(interaction.channel)
        await interaction.channel.delete(reason="Ticket closed using the close button.")


class KeepTicketOpenButton(discord.ui.Button):
    def __init__(self, bot):
        super().__init__(label="Keep open", style=discord.ButtonStyle.primary, custom_id="atc365:ticket:keep_open")
        self.bot = bot

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        row = await self.bot.db.fetchone(
            "SELECT opener_id, status FROM tickets WHERE channel_id=?",
            (interaction.channel_id,),
        )
        if not row or row["status"] != "open":
            return await interaction.followup.send("This ticket is no longer open.", ephemeral=True)
        if interaction.user.id != row["opener_id"] and not is_staff(interaction.user):
            return await interaction.followup.send("Only the ticket requester or staff can keep this ticket open.", ephemeral=True)
        await self.bot.db.execute(
            "UPDATE tickets SET pending_close_at=NULL WHERE channel_id=?",
            (interaction.channel_id,),
        )
        await interaction.followup.send("The closure request has been cancelled. The ticket will remain open.", ephemeral=True)
        self.disabled = True
        await interaction.message.edit(view=self.view)


class CloseTicketModal(discord.ui.Modal, title="Request ticket closure"):
    reason = discord.ui.TextInput(
        label="Reason",
        placeholder="Why is this ticket being closed?",
        max_length=500,
    )

    def __init__(self, bot):
        super().__init__()
        self.bot = bot

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        row = await self.bot.db.fetchone(
            "SELECT * FROM tickets WHERE channel_id=? AND status='open'",
            (interaction.channel_id,),
        )
        if not row:
            return await interaction.followup.send(
                "This ticket is not open.", ephemeral=True
            )
        deadline = time.time() + 24 * 60 * 60
        await self.bot.db.execute(
            "UPDATE tickets SET pending_close_at=? WHERE channel_id=?",
            (deadline, interaction.channel_id),
        )
        await interaction.followup.send(view=KeepTicketOpenView(self.bot, self.reason.value))


async def make_transcript(channel):
    TRANSCRIPT_DIR.mkdir(exist_ok=True)
    messages = [m async for m in channel.history(limit=None, oldest_first=True)]
    body = []
    for message in messages:
        content = html.escape(message.content or "[no text]")
        body.append(
            f"<article><b>{html.escape(str(message.author))}</b> "
            f"<time>{message.created_at.isoformat()}</time><p>{content}</p></article>"
        )
    doc = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>ATC365 Ticket Transcript</title>"
        "<style>body{font:15px Arial;max-width:900px;margin:2rem auto;"
        "background:#10141c;color:#eee}article{padding:1rem;border-bottom:1px solid #333}"
        "time{color:#aaa;font-size:12px}p{white-space:pre-wrap}</style>"
        "</head><body>" + "".join(body) + "</body></html>"
    )
    (TRANSCRIPT_DIR / f"{channel.id}.html").write_text(doc, encoding="utf-8")


class Tickets(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.auto_close_loop.start()

    def cog_unload(self):
        self.auto_close_loop.cancel()

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        row = await self.bot.db.fetchone(
            "SELECT opener_id, pending_close_at FROM tickets WHERE channel_id=? AND status='open'",
            (message.channel.id,),
        )
        if row and row["opener_id"] == message.author.id and row["pending_close_at"] is not None:
            await self.bot.db.execute(
                "UPDATE tickets SET pending_close_at=NULL WHERE channel_id=?",
                (message.channel.id,),
            )
            await message.channel.send("The ticket closure request has been cancelled because the requester replied.")

    @tasks.loop(seconds=60)
    async def auto_close_loop(self):
        rows = await self.bot.db.fetchall(
            "SELECT * FROM tickets WHERE status='open' AND pending_close_at IS NOT NULL AND pending_close_at<=?",
            (time.time(),),
        )
        for row in rows:
            channel = self.bot.get_channel(row["channel_id"])
            if not channel:
                continue
            await self.bot.db.execute(
                "UPDATE tickets SET status='closed', pending_close_at=NULL WHERE channel_id=?",
                (channel.id,),
            )
            await make_transcript(channel)
            opener = channel.guild.get_member(row["opener_id"])
            if opener:
                await channel.set_permissions(opener, view_channel=True, send_messages=False, read_message_history=True)
            await channel.send(
                "This ticket has been closed due to no response to the closure request. "
                "The ticket channel will now be deleted. A transcript has been saved."
            )
            await channel.delete(reason="Ticket automatically closed after 24 hours without a response.")

    @auto_close_loop.before_loop
    async def before_auto_close(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="ticket_panel", description="Post the ATC365 ticket panel.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def ticket_panel(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        await interaction.channel.send(view=TicketPanelView(self.bot))
        await interaction.followup.send("Ticket panel posted.", ephemeral=True)


    @app_commands.command(name="report_panel", description="Post the ATC365 report panel in its dedicated channel.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def report_panel(self, interaction: discord.Interaction):
        channel_id = env_int("REPORT_PANEL_CHANNEL_ID")
        channel = interaction.guild.get_channel(channel_id) if interaction.guild and channel_id else None
        if not isinstance(channel, discord.TextChannel):
            return await interaction.response.send_message(
                "Set REPORT_PANEL_CHANNEL_ID to the dedicated report panel channel in the .env file.",
                ephemeral=True,
            )
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            webhook = await channel.create_webhook(name="ATC365")
            try:
                await webhook.send(
                    view=ReportPanelView(self.bot),
                    username="ATC365",
                    avatar_url="https://api.dweeb.faizo.net/api/avatar/78264faac039a6384262c38a6076dcbc5b36649b75f893a37ae21aeee3fee950.png",
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            finally:
                await webhook.delete()
        except discord.Forbidden:
            return await interaction.followup.send(
                "I need Manage Webhooks and Send Messages permissions in the report panel channel.",
                ephemeral=True,
            )
        await interaction.followup.send(f"Report panel posted in {channel.mention}.", ephemeral=True)

    @app_commands.command(
        name="ticket_greeting",
        description="Set your personal greeting used when you claim a ticket.",
    )
    async def ticket_greeting(self, interaction: discord.Interaction, message: str):
        if not is_staff(interaction.user):
            return await interaction.response.send_message(
                "This command is for staff.", ephemeral=True
            )
        if not message.strip() or len(message) > 300:
            return await interaction.response.send_message(
                "Greeting must be between 1 and 300 characters.", ephemeral=True
            )
        await interaction.response.defer(ephemeral=True, thinking=True)
        await self.bot.db.execute(
            "INSERT INTO staff_greetings(user_id,greeting) VALUES(?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET greeting=excluded.greeting",
            (interaction.user.id, message.strip()),
        )
        await interaction.followup.send(
            "Your ticket claim greeting has been saved. Use the {user} placeholder "
            "where you want your mention to appear.",
            ephemeral=True,
        )


async def setup(bot):
    await bot.add_cog(Tickets(bot))
