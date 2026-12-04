import os
import sqlite3
from datetime import datetime, timezone

from aiogram import F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

DB_PATH = os.getenv("BOT_DB_PATH", "wallet_bot.sqlite3")


def db():
    return sqlite3.connect(DB_PATH)


def init_db():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS users(
                user_id INTEGER PRIMARY KEY,
                username TEXT NOT NULL DEFAULT '',
                full_name TEXT NOT NULL DEFAULT '',
                joined_at TEXT NOT NULL
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS requests(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                target TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                admin_note TEXT NOT NULL DEFAULT ''
            )
        """)


def is_admin(user_id: int, admin_id: int) -> bool:
    return user_id == admin_id


def admin_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Статистика", callback_data="adm_stats")],
        [InlineKeyboardButton(text="🕓 Последние заявки", callback_data="adm_requests")],
        [InlineKeyboardButton(text="👥 Пользователи", callback_data="adm_users")],
    ])


def register_admin_handlers(dp, admin_id: int):
    async def open_admin(message: Message):
        if not is_admin(message.from_user.id, admin_id):
            await message.answer("⛔ Нет доступа.")
            return
        await message.answer("🛠 Панель администратора", reply_markup=admin_menu())

    async def open_admin_alias(message: Message):
        # Telegram slash commands официально обычно используют латиницу;
        # этот обработчик также ловит текст /адм.
        if (message.text or "").strip().lower() not in ("/адм", "/адм@"):
            return
        await open_admin(message)

    async def stats(callback: CallbackQuery):
        if not is_admin(callback.from_user.id, admin_id):
            await callback.answer("Нет доступа", show_alert=True)
            return
        with db() as con:
            users = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            total = con.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
            received = con.execute(
                "SELECT COUNT(*) FROM requests WHERE status='received'"
            ).fetchone()[0]
            reviewed = con.execute(
                "SELECT COUNT(*) FROM requests WHERE status='reviewed'"
            ).fetchone()[0]
        await callback.message.answer(
            f"📊 Статистика\n\n"
            f"Пользователей: {users}\n"
            f"Всего заявок: {total}\n"
            f"Ожидают проверки: {received}\n"
            f"Проверены администратором: {reviewed}"
        )
        await callback.answer()

    async def requests(callback: CallbackQuery):
        if not is_admin(callback.from_user.id, admin_id):
            await callback.answer("Нет доступа", show_alert=True)
            return
        with db() as con:
            rows = con.execute(
                """SELECT id, user_id, target, status, created_at
                   FROM requests ORDER BY id DESC LIMIT 15"""
            ).fetchall()
        if not rows:
            text = "Заявок пока нет."
        else:
            lines = ["🕓 Последние заявки:"]
            for rid, uid, target, status, created in rows:
                lines.append(f"№{rid} · {target} · {status} · user {uid}")
            text = "\n".join(lines)
        await callback.message.answer(text)
        await callback.answer()

    async def users(callback: CallbackQuery):
        if not is_admin(callback.from_user.id, admin_id):
            await callback.answer("Нет доступа", show_alert=True)
            return
        with db() as con:
            rows = con.execute(
                "SELECT user_id, username, full_name FROM users ORDER BY joined_at DESC LIMIT 20"
            ).fetchall()
        if not rows:
            text = "Пользователей пока нет."
        else:
            lines = ["👥 Последние пользователи:"]
            for uid, username, full_name in rows:
                handle = f"@{username}" if username else full_name
                lines.append(f"{uid} · {handle}")
            text = "\n".join(lines)
        await callback.message.answer(text)
        await callback.answer()

    dp.message.register(open_admin, Command("admin"))
    dp.message.register(open_admin_alias, F.text.startswith("/адм"))
    dp.callback_query.register(stats, F.data == "adm_stats")
    dp.callback_query.register(requests, F.data == "adm_requests")
    dp.callback_query.register(users, F.data == "adm_users")
