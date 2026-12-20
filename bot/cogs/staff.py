import discord
from discord import app_commands
from discord.ext import commands
from bot.utils import atc_embed, staff_role_map, is_staff, send_log

class Staff(commands.Cog):
    def __init__(self, bot): self.bot = bot

    async def change_rank(self, interaction, member, rank, action):
        if not is_staff(interaction.user):
            return await interaction.response.send_message("Only authorised ATC365 staff can use this command.", ephemeral=True)
        mapping = staff_role_map()
        if action == "demote" and rank.lower() == "none":
            for rid in mapping.values():
                old_role = interaction.guild.get_role(rid)
                if old_role and old_role in member.roles:
                    await member.remove_roles(old_role, reason=f"ATC365 staff demotion by {interaction.user}")
            await interaction.response.send_message(embed=atc_embed("Staff Demoted", f"{member.mention} had all configured staff ranks removed."))
            return
        if rank not in mapping:
            return await interaction.response.send_message(f"Rank **{rank}** is not in STAFF_ROLE_MAP. Configure it in .env.", ephemeral=True)
        role = interaction.guild.get_role(mapping[rank])
        if not role: return await interaction.response.send_message("That configured role could not be found.", ephemeral=True)
        if role >= interaction.guild.me.top_role:
            return await interaction.response.send_message("The bot's role must be above the staff rank role.", ephemeral=True)
        staff_roles = [interaction.guild.get_role(rid) for rid in mapping.values()]
        staff_roles = [r for r in staff_roles if r and r in member.roles]
        if action in ("hire", "promote"):
            await member.add_roles(role, reason=f"ATC365 staff {action} by {interaction.user}")
        if action in ("promote", "demote"):
            for old in staff_roles:
                if old.id != role.id:
                    await member.remove_roles(old, reason=f"ATC365 staff {action} by {interaction.user}")
        await interaction.response.send_message(embed=atc_embed(f"Staff {action.title()}", f"{member.mention} → **{rank}**\nBy {interaction.user.mention}"))
        await send_log(interaction.guild, atc_embed(f"Staff {action.title()}", f"{member} → {rank}\nBy {interaction.user}"))

    @app_commands.command(name="staff_hire", description="Hire a member into an ATC365 staff rank.")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def hire(self, interaction: discord.Interaction, member: discord.Member, rank: str):
        await self.change_rank(interaction, member, rank, "hire")

    @app_commands.command(name="staff_promote", description="Promote a staff member to a new rank.")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def promote(self, interaction: discord.Interaction, member: discord.Member, rank: str):
        await self.change_rank(interaction, member, rank, "promote")

    @app_commands.command(name="staff_demote", description="Demote a staff member to a lower rank, or 'None' to remove staff ranks.")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def demote(self, interaction: discord.Interaction, member: discord.Member, rank: str = "None"):
        await self.change_rank(interaction, member, rank, "demote")

async def setup(bot): await bot.add_cog(Staff(bot))
