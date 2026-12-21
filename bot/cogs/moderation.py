import discord
from discord import app_commands
from discord.ext import commands
from datetime import timedelta
from bot.utils import atc_embed, send_log, staff_role_ids


async def staff_role_only(interaction: discord.Interaction) -> bool:
    # The server owner can always use moderation commands.
    if interaction.guild and interaction.guild.owner_id == interaction.user.id:
        return True
    allowed_role_ids = set(staff_role_ids())
    return isinstance(interaction.user, discord.Member) and any(
        role.id in allowed_role_ids for role in interaction.user.roles
    )

class Moderation(commands.Cog):
    def __init__(self, bot): self.bot = bot

    async def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CheckFailure):
            message = "You need an ATC365 staff role to use moderation commands."
            if interaction.response.is_done():
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
            return
        raise error

    @app_commands.command(name="kick", description="Kick a member from ATC365.")
    @app_commands.check(staff_role_only)
    async def kick(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        if member.top_role >= interaction.user.top_role and interaction.guild.owner_id != interaction.user.id:
            return await interaction.response.send_message("You cannot kick someone with an equal or higher role.", ephemeral=True)
        await member.kick(reason=f"{interaction.user}: {reason}")
        await interaction.response.send_message(embed=atc_embed("Member kicked", f"{member.mention} was kicked.\n**Reason:** {reason}"))
        await send_log(interaction.guild, atc_embed("Kick", f"{member} ({member.id})\nBy: {interaction.user.mention}\nReason: {reason}"))

    @app_commands.command(name="ban", description="Ban a member from ATC365.")
    @app_commands.check(staff_role_only)
    async def ban(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        if member.top_role >= interaction.user.top_role and interaction.guild.owner_id != interaction.user.id:
            return await interaction.response.send_message("You cannot ban someone with an equal or higher role.", ephemeral=True)
        await member.ban(reason=f"{interaction.user}: {reason}")
        await interaction.response.send_message(embed=atc_embed("Member banned", f"{member} was banned.\n**Reason:** {reason}"))
        await send_log(interaction.guild, atc_embed("Ban", f"{member} ({member.id})\nBy: {interaction.user.mention}\nReason: {reason}"))

    @app_commands.command(name="timeout", description="Timeout a member for a number of minutes.")
    @app_commands.check(staff_role_only)
    async def timeout(self, interaction: discord.Interaction, member: discord.Member, minutes: app_commands.Range[int, 1, 40320], reason: str = "No reason provided"):
        if member.top_role >= interaction.user.top_role and interaction.guild.owner_id != interaction.user.id:
            return await interaction.response.send_message("You cannot timeout someone with an equal or higher role.", ephemeral=True)
        await member.timeout(timedelta(minutes=minutes), reason=f"{interaction.user}: {reason}")
        await interaction.response.send_message(embed=atc_embed("Timeout issued", f"{member.mention} was timed out for **{minutes} minutes**.\n**Reason:** {reason}"))

    @app_commands.command(name="warn", description="Issue a warning to a member.")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warn(self, interaction: discord.Interaction, member: discord.Member, reason: str):
        await self.bot.db.execute("INSERT INTO warnings(guild_id,user_id,moderator_id,reason) VALUES(?,?,?,?)", (interaction.guild_id, member.id, interaction.user.id, reason))
        row = await self.bot.db.fetchone("SELECT COUNT(*) AS n FROM warnings WHERE guild_id=? AND user_id=?", (interaction.guild_id, member.id))
        await interaction.response.send_message(embed=atc_embed("Warning issued", f"{member.mention} has been warned.\n**Reason:** {reason}\n**Total warnings:** {row['n']}"))
        await send_log(interaction.guild, atc_embed("Warning", f"{member} ({member.id})\nBy: {interaction.user.mention}\nReason: {reason}"))

    @app_commands.command(name="warnings", description="View a member's warning history.")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warnings(self, interaction: discord.Interaction, member: discord.Member):
        rows = await self.bot.db.fetchall("SELECT reason, moderator_id, created_at FROM warnings WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 10", (interaction.guild_id, member.id))
        if not rows:
            return await interaction.response.send_message(f"{member.mention} has no recorded warnings.", ephemeral=True)
        lines = [f"• {r['reason']} — <@{r['moderator_id']}> ({r['created_at']})" for r in rows]
        await interaction.response.send_message(embed=atc_embed(f"Warnings: {member}", "\n".join(lines)), ephemeral=True)

async def setup(bot): await bot.add_cog(Moderation(bot))
