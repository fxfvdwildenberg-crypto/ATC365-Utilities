import logging
import os

import aiohttp
import discord
from discord.ext import commands, tasks

log = logging.getLogger("atc365.roblox_verification")

DEFAULT_VERIFIED_ROLE_ID = 1513928483405955082


class RobloxVerification(commands.Cog):
    """Sync completed ATC365 Roblox links to the Discord member."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._session: aiohttp.ClientSession | None = None

    async def cog_load(self):
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=20),
            headers={
                "apikey": os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip(),
                "Authorization": f"Bearer {os.getenv('SUPABASE_SERVICE_ROLE_KEY', '').strip()}",
                "Accept": "application/json",
            },
        )
        self.sync_verified_members.start()

    async def cog_unload(self):
        self.sync_verified_members.cancel()
        if self._session and not self._session.closed:
            await self._session.close()

    async def fetch_verified_profiles(self) -> list[dict]:
        base_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        if not base_url or not service_key:
            log.warning("Roblox role sync disabled: SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY is missing.")
            return []
        if not self._session or self._session.closed:
            return []

        profiles: list[dict] = []
        offset = 0
        while True:
            headers = {"Range": f"{offset}-{offset + 999}", "Range-Unit": "items"}
            url = f"{base_url}/rest/v1/profiles"
            params = {
                "select": "discord_id,roblox_username,country",
                "discord_id": "not.is.null",
                "roblox_username": "not.is.null",
                "order": "id.asc",
            }
            async with self._session.get(url, params=params, headers=headers) as response:
                if response.status >= 400:
                    body = (await response.text())[:500]
                    raise RuntimeError(f"Supabase returned HTTP {response.status}: {body}")
                batch = await response.json()

            if not isinstance(batch, list):
                raise RuntimeError("Supabase returned an unexpected profiles response.")
            profiles.extend(batch)
            if len(batch) < 1000:
                break
            offset += len(batch)
        return profiles

    @tasks.loop(seconds=45)
    async def sync_verified_members(self):
        guild_id = int(os.getenv("GUILD_ID", "0") or 0)
        role_id = int(os.getenv("VERIFIED_ROLE_ID", str(DEFAULT_VERIFIED_ROLE_ID)) or DEFAULT_VERIFIED_ROLE_ID)
        if not guild_id:
            log.warning("Roblox role sync is waiting for GUILD_ID.")
            return

        guild = self.bot.get_guild(guild_id)
        if guild is None:
            log.warning("Roblox role sync cannot find configured guild %s.", guild_id)
            return
        role = guild.get_role(role_id)
        if role is None:
            log.error("Verified role %s was not found in guild %s", role_id, guild_id)
            return

        try:
            profiles = await self.fetch_verified_profiles()
        except (aiohttp.ClientError, RuntimeError, ValueError):
            log.exception("Could not retrieve verified ATC365 profiles from Supabase.")
            return

        welcome_cog = self.bot.get_cog("Welcome")
        roles_added = 0
        welcomes_sent = 0
        already_verified = 0

        log.info("Starting verified-member backfill: checking %s linked profiles.", len(profiles))
        for profile in profiles:
            discord_id = str(profile.get("discord_id") or "").strip()
            roblox_username = str(profile.get("roblox_username") or "").strip()
            country = str(profile.get("country") or "").strip()
            if not discord_id.isdigit() or not roblox_username:
                continue

            member_id = int(discord_id)
            member = guild.get_member(member_id)
            if member is None:
                try:
                    member = await guild.fetch_member(member_id)
                except discord.NotFound:
                    continue
                except (discord.Forbidden, discord.HTTPException):
                    log.warning("Could not fetch Discord member %s.", member_id, exc_info=True)
                    continue

            role_was_added = False
            if role not in member.roles:
                try:
                    await member.add_roles(role, reason="ATC365 website Roblox verification completed")
                    role_was_added = True
                    roles_added += 1
                    log.info("Assigned Verified role to existing linked account %s (%s).", member, member.id)
                except (discord.Forbidden, discord.HTTPException):
                    log.warning("Could not assign Verified role to %s (%s).", member, member.id, exc_info=True)
                    continue

            else:
                already_verified += 1

            if member.nick != roblox_username:
                try:
                    await member.edit(nick=roblox_username, reason="ATC365 website Roblox verification completed")
                except (discord.Forbidden, discord.HTTPException):
                    log.warning("Could not set Roblox nickname for %s (%s).", member, member.id, exc_info=True)

            # Send welcome only after Discord confirms that the Verified role was added.
            if role_was_added and welcome_cog is not None:
                channel = await welcome_cog.get_welcome_channel(guild)
                if channel is not None:
                    try:
                        from bot.cogs.welcome import language_for_country
                        await welcome_cog.send_welcome(channel, member, language_for_country(country))
                        welcomes_sent += 1
                        log.info("Sent post-verification welcome for %s (%s).", member, member.id)
                    except (discord.Forbidden, discord.HTTPException):
                        log.exception("Could not send post-verification welcome for %s.", member.id)

    @sync_verified_members.before_loop
    async def before_sync(self):
        await self.bot.wait_until_ready()
        log.info("Verified-member backfill is ready; linked accounts will be checked on startup and every 45 seconds.")


async def setup(bot: commands.Bot):
    await bot.add_cog(RobloxVerification(bot))
