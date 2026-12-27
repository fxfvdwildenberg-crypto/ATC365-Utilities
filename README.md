# ATC365 Utility Bot

A modular Discord bot for ATC365 built with Python 3.11+ and discord.py 2.x.

## Features
- Moderation: kick, ban, timeout, warnings and warning history
- Giveaways with join buttons and automatic winner selection
- Components V2 ticket panel for General Support and Partnership, with staff-role pings, private ticket channels named support-username / partnership-username, claim, personal staff greeting, close-with-reason, reopen and HTML transcripts
- Session announcements
- Staff hire, promotion and demotion with configurable role mappings
- Do Not Disturb role toggle
- Event announcements with Attend button and opt-in reminders
- Welcome embed for new members, with avatar thumbnail and configurable message
- Counting channel game with persistent count/user state
- Automatic Roblox verification sync: assigns the Verified role and sets the Discord nickname to the linked Roblox username
- Automatic channel inventory: records every channel visible to the bot, then updates the inventory when channels are created, renamed, moved or deleted
- SQLite persistence and environment-based configuration

## Setup
1. Create a Discord application and bot at https://discord.com/developers/applications.
2. Enable **Server Members Intent** and **Message Content Intent** under Bot → Privileged Gateway Intents.
3. Invite it with the `bot` and `applications.commands` scopes. Grant only the permissions it needs:
   - Manage Channels, Manage Roles, Manage Messages
   - Kick Members, Ban Members, Moderate Members
   - Send Messages, Embed Links, Read Message History, View Channels
   - Manage Nicknames (the bot's highest role must be above the Verified role)
4. Copy `.env.example` to `.env` and fill in the values.
5. Install dependencies and run:

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Set `GUILD_ID` to your ATC365 server ID for fast command registration while testing. For automatic Roblox verification sync, set `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `VERIFIED_ROLE_ID` in the hosting environment. The service-role key is a private server secret: never put it in website/browser code or commit it to GitHub. The bot checks linked profiles every 5 seconds, so newly completed website verifications are usually applied within a few seconds. Discord role hierarchy and channel permissions still apply.
Set `SYNC_COMMANDS=true` for one startup when you need to register or update slash commands, then set it back to `false`. With it disabled, ordinary restarts do not send command-sync requests.

## Channel inventory
No command or extra environment variable is required. On startup and reconnect, the bot scans the guild channels it can see and stores their IDs, names, types, category names, positions and NSFW flags in the `channel_inventory` SQLite table. Channel create, update and delete events keep that table current.

To include every ATC365 channel, grant the bot role **View Channels** at the server/category level and check private categories individually. Discord permissions still apply: the bot cannot see a channel where its role is denied access. It does not read or store channel messages as part of this feature.

## Configure ticket categories and staff roles
Create Discord category channels and roles, then put their IDs in `.env`.
The bot will create ticket channels under the configured categories.
`TICKET_SUPPORT_CATEGORY_ID` and `TICKET_PARTNERSHIP_CATEGORY_ID` may point to the same category.

`STAFF_ROLE_MAP` is JSON mapping rank names to Discord role IDs, for example:
```json
{"Trainee": 123456789012345678, "Junior Staff": 234567890123456789, "Senior Staff": 345678901234567890}
```
The `/staff_hire`, `/staff_promote` and `/staff_demote` commands use this mapping.

## Ticket transcript website
Closed tickets are currently saved as HTML files in `transcripts/`. A public transcript website is not configured yet; the transcript output can be connected to one later.

## Security
- Never commit `.env` or your bot token.
- Keep the bot's role above roles it needs to assign.
- Only give staff commands to trusted staff roles.
- Review role IDs and channel IDs before inviting the bot.
