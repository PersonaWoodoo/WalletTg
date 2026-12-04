import aiosqlite
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

DB_PATH = "requests.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                identifier TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'received'
            )
        """)
        await db.commit()

async def add_request(user_id: int, identifier: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO requests (user_id, identifier) VALUES (?, ?)",
            (user_id, identifier)
        )
        await db.commit()
        return cursor.lastrowid

def register_admin_handlers(dp, admin_id: int):
    router = Router()

    @router.message(Command("admin"))
    @router.message(lambda message: (message.text or "").strip() == "/адм")
    async def admin_panel(message: Message):
        if message.from_user.id != admin_id:
            return

        async with aiosqlite.connect(DB_PATH) as db:
            cursor = await db.execute("SELECT COUNT(*) FROM requests")
            total = (await cursor.fetchone())[0]

        await message.answer(f"Админ-панель\nВсего заявок: {total}")

    dp.include_router(router)
