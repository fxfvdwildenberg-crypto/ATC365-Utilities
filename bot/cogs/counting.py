import re
import discord
from discord.ext import commands
from bot.utils import env_int

class Counting(commands.Cog):
    def __init__(self, bot): self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot: return
        channel_id = env_int("COUNTING_CHANNEL_ID")
        if not channel_id or message.channel.id != channel_id: return
        row = await self.bot.db.fetchone("SELECT * FROM counts WHERE guild_id=?", (message.guild.id,))
        if not row:
            await self.bot.db.execute("INSERT INTO counts(guild_id,channel_id,current_count,last_user_id) VALUES(?,?,0,NULL)", (message.guild.id, channel_id))
            row = {"current_count": 0, "last_user_id": None}
        match = re.fullmatch(r"\s*(\d+)\s*", message.content)
        expected = row["current_count"] + 1
        if not match or int(match.group(1)) != expected or row["last_user_id"] == message.author.id:
            await message.add_reaction("❌")
            await message.channel.send("Counting reset! The next number is **1**.", delete_after=8)
            await self.bot.db.execute("UPDATE counts SET current_count=0,last_user_id=NULL WHERE guild_id=?", (message.guild.id,))
            return
        await self.bot.db.execute("UPDATE counts SET current_count=?,last_user_id=? WHERE guild_id=?", (expected, message.author.id, message.guild.id))
        await message.add_reaction("✅")

async def setup(bot): await bot.add_cog(Counting(bot))
