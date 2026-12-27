import aiosqlite

class Database:
    def __init__(self, path: str):
        self.path = path
        self.conn = None

    async def connect(self):
        self.conn = await aiosqlite.connect(self.path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, moderator_id INTEGER NOT NULL,
            reason TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS staff_greetings (
            user_id INTEGER PRIMARY KEY, greeting TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tickets (
            channel_id INTEGER PRIMARY KEY, guild_id INTEGER NOT NULL,
            opener_id INTEGER NOT NULL, ticket_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open', claimed_by INTEGER, pending_close_at REAL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS giveaways (
            message_id INTEGER PRIMARY KEY, guild_id INTEGER NOT NULL,
            channel_id INTEGER NOT NULL, prize TEXT NOT NULL,
            ends_at REAL NOT NULL, winners INTEGER NOT NULL,
            ended INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS giveaway_entries (
            message_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            PRIMARY KEY(message_id, user_id)
        );
        CREATE TABLE IF NOT EXISTS events (
            message_id INTEGER PRIMARY KEY, guild_id INTEGER NOT NULL,
            channel_id INTEGER NOT NULL, title TEXT NOT NULL,
            starts_at REAL NOT NULL, reminder_minutes INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS event_attendees (
            message_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            reminded INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(message_id, user_id)
        );
        CREATE TABLE IF NOT EXISTS counts (
            guild_id INTEGER PRIMARY KEY, channel_id INTEGER NOT NULL,
            current_count INTEGER NOT NULL DEFAULT 0, last_user_id INTEGER
        );
        CREATE TABLE IF NOT EXISTS channel_inventory (
            guild_id INTEGER NOT NULL,
            channel_id INTEGER NOT NULL,
            channel_name TEXT NOT NULL,
            channel_type TEXT NOT NULL,
            category_id INTEGER,
            category_name TEXT,
            position INTEGER NOT NULL DEFAULT 0,
            is_nsfw INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (guild_id, channel_id)
        );
        """)
        async with self.conn.execute("PRAGMA table_info(tickets)") as cursor:
            columns = await cursor.fetchall()
        if not any(column["name"] == "pending_close_at" for column in columns):
            await self.conn.execute("ALTER TABLE tickets ADD COLUMN pending_close_at REAL")
        await self.conn.commit()

    async def execute(self, query, params=()):
        async with self.conn.execute(query, params) as cur:
            await self.conn.commit()
            return cur

    async def fetchone(self, query, params=()):
        async with self.conn.execute(query, params) as cur:
            return await cur.fetchone()

    async def fetchall(self, query, params=()):
        async with self.conn.execute(query, params) as cur:
            return await cur.fetchall()

    async def close(self):
        if self.conn:
            await self.conn.close()
