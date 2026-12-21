import discord
from discord import app_commands
from discord.ext import commands
from bot.utils import atc_embed, staff_role_map, is_staff, send_log

class Staff(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def change_rank(self, interaction, member, rank, action):
        if not is_staff(interaction.user):
            return await interaction.response.send_message("Only authorised ATC365 staff can use this command.", ephemeral=True)

        mapping = staff_role_map()
        current_roles = [interaction.guild.get_role(rid) for rid in mapping.values()]
        current_roles = [r for r in current_roles if r and r in member.roles]
        removed = []
        added = []

        if action == "demote" and rank.lower() == "none":
            for old_role in current_roles:
                await member.remove_roles(old_role, reason=f"ATC365 staff demotion by {interaction.user}")
                removed.append(old_role)
        else:
            if rank not in mapping:
                return await interaction.response.send_message(f"Rank **{rank}** is not in STAFF_ROLE_MAP. Configure it in .env.", ephemeral=True)
            new_role = interaction.guild.get_role(mapping[rank])
            if not new_role:
                return await interaction.response.send_message("That configured role could not be found.", ephemeral=True)
            if new_role >= interaction.guild.me.top_role:
                return await interaction.response.send_message("The bot's role must be above the staff rank role.", ephemeral=True)

            if action == "hire":
                if new_role not in member.roles:
                    await member.add_roles(new_role, reason=f"ATC365 staff hire by {interaction.user}")
                    added.append(new_role)
            else:
                for old_role in current_roles:
                    if old_role.id != new_role.id:
                        await member.remove_roles(old_role, reason=f"ATC365 staff {action} by {interaction.user}")
                        removed.append(old_role)
                if new_role not in member.roles:
                    await member.add_roles(new_role, reason=f"ATC365 staff {action} by {interaction.user}")
                    added.append(new_role)

        removed_text = ", ".join(r.mention for r in removed) if removed else "None"
        added_text = ", ".join(r.mention for r in added) if added else "None"
        description = (
            f"**Member:** {member.mention}\n"
            f"**Removed role:** {removed_text}\n"
            f"**Added role:** {added_text}\n"
            f"**Action by:** {interaction.user.mention}"
        )
        view = atc_embed(f"Staff {action.title()}", description)
        await interaction.response.send_message(view=view)
        await send_log(interaction.guild, atc_embed(f"Staff {action.title()}", description))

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

async def setup(bot):
    await bot.add_cog(Staff(bot))
