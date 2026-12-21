import json
import os
import discord

def env_int(name: str, default: int = 0) -> int:
    try:
        return int(os.getenv(name, str(default)).strip() or default)
    except ValueError:
        return default

def staff_role_ids() -> list[int]:
    raw = os.getenv("TICKET_STAFF_ROLE_IDS", "")
    return [int(x.strip()) for x in raw.split(",") if x.strip().isdigit()]

def is_staff(member: discord.Member) -> bool:
    configured = set(staff_role_ids())
    return member.guild_permissions.manage_channels or any(r.id in configured for r in member.roles)

def staff_role_map() -> dict[str, int]:
    try:
        value = json.loads(os.getenv("STAFF_ROLE_MAP", "{}"))
        return {str(k): int(v) for k, v in value.items()}
    except (ValueError, TypeError):
        return {}

def atc_embed(title: str, description: str = "") -> discord.ui.LayoutView:
    view = discord.ui.LayoutView(timeout=None)
    view.add_item(discord.ui.Container(
        discord.ui.TextDisplay(f"**ATC365 | {title}**\n{description}"),
        accent_colour=None,
    ))
    return view

async def send_log(guild: discord.Guild, view: discord.ui.LayoutView):
    channel_id = env_int("LOG_CHANNEL_ID")
    channel = guild.get_channel(channel_id) if channel_id else None
    if isinstance(channel, discord.TextChannel):
        await channel.send(view=view)
