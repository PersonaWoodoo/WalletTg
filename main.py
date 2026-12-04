import asyncio
import logging
import os
import sqlite3
from datetime import datetime, timezone

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    BotCommand
)
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

from admin import register_admin_handlers, init_db, DB_PATH

BOT_TOKEN = os.getenv("BOT_TOKEN" , "9035274349:AAGdW4uhOXVm688olMSbBQ6hv-Pdq5Rrgng").strip()
ADMIN_ID = 7797287335

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("wallet-bot")


class ActivationForm(StatesGroup):
    waiting_for_target = State()


def db():
    return sqlite3.connect(DB_PATH)


def save_user(user_id: int, username: str | None, full_name: str):
    with db() as con:
        con.execute(
            """INSERT INTO users(user_id, username, full_name, joined_at)
               VALUES(?,?,?,?)
               ON CONFLICT(user_id) DO UPDATE SET
                 username=excluded.username, full_name=excluded.full_name""",
            (user_id, username or "", full_name, datetime.now(timezone.utc).isoformat())
        )


def create_request(user_id: int, target: str) -> int:
    with db() as con:
        cur = con.execute(
            """INSERT INTO requests(user_id, target, status, created_at)
               VALUES(?,?,?,?)""",
            (user_id, target, "received", datetime.now(timezone.utc).isoformat())
        )
        return int(cur.lastrowid)


def get_request(request_id: int):
    with db() as con:
        return con.execute(
            "SELECT id, user_id, target, status, admin_note FROM requests WHERE id=?",
            (request_id,)
        ).fetchone()


def user_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🟢 Активировать кошелёк", callback_data="activate")],
        [InlineKeyboardButton(text="📋 Мои заявки", callback_data="my_requests")],
        [InlineKeyboardButton(text="ℹ️ Помощь", callback_data="help")]
    ])


async def start(message: Message):
    u = message.from_user
    save_user(u.id, u.username, u.full_name)
    await message.answer(
        "👋 Добро пожаловать!\n\n"
        "Здесь можно отправить заявку на активацию профильной карточки кошелька.\n"
        "Важно: бот принимает заявку и передаёт её администратору. "
        "Самостоятельная активация кошелька пока не подключена.",
        reply_markup=user_keyboard()
    )


async def activate(callback: CallbackQuery, state: FSMContext):
    await state.set_state(ActivationForm.waiting_for_target)
    await callback.message.answer(
        "Отправьте Telegram @username или числовой Telegram ID получателя.\n\n"
        "Не отправляйте пароль, код входа, seed-фразу или приватный ключ."
    )
    await callback.answer()


async def receive_target(message: Message, state: FSMContext, bot: Bot):
    raw = (message.text or "").strip()
    if not raw or len(raw) > 64 or any(ch.isspace() for ch in raw):
        await message.answer("Не удалось распознать значение. Пришлите @username или числовой ID.")
        return

    target = raw.lstrip("@")
    if not (target.isdigit() or (target.replace("_", "").isalnum() and target[0].isalpha())):
        await message.answer("Формат не подходит. Пришлите @username или числовой ID.")
        return

    req_id = create_request(message.from_user.id, target)
    await state.clear()
    await message.answer(
        f"✅ Заявка №{req_id} принята.\n"
        "Статус: 🕓 Ожидает проверки администратора.\n\n"
        "Это пока только регистрация заявки — кошелёк не активирован."
    )
    try:
        await bot.send_message(
            ADMIN_ID,
            f"🆕 Новая заявка №{req_id}\n"
            f"От пользователя: {message.from_user.id}\n"
            f"Получатель: {target}\n"
            "Статус: ожидает проверки."
        )
    except Exception:
        log.exception("Не удалось уведомить администратора")


async def my_requests(callback: CallbackQuery):
    with db() as con:
        rows = con.execute(
            """SELECT id, target, status, created_at FROM requests
               WHERE user_id=? ORDER BY id DESC LIMIT 10""",
            (callback.from_user.id,)
        ).fetchall()
    if not rows:
        text = "У вас пока нет заявок."
    else:
        lines = ["📋 Ваши последние заявки:"]
        for rid, target, status, created in rows:
            lines.append(f"№{rid} · {target} · {status}")
        text = "\n".join(lines)
    await callback.message.answer(text)
    await callback.answer()


async def help_handler(callback: CallbackQuery):
    await callback.message.answer(
        "Бот собирает заявки и уведомляет администратора.\n"
        "Не отправляйте боту пароли, коды Telegram, seed-фразы или приватные ключи."
    )
    await callback.answer()


async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Ввод отменён. Нажмите /start, чтобы открыть меню.")


async def main():
    if not BOT_TOKEN:
        raise RuntimeError("Укажите BOT_TOKEN в переменных окружения.")
    init_db()
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.message.register(start, CommandStart())
    dp.message.register(cancel, Command("cancel"))
    dp.callback_query.register(activate, F.data == "activate")
    dp.callback_query.register(my_requests, F.data == "my_requests")
    dp.callback_query.register(help_handler, F.data == "help")
    dp.message.register(receive_target, ActivationForm.waiting_for_target)

    register_admin_handlers(dp, ADMIN_ID)

    await bot.set_my_commands([
        BotCommand(command="start", description="Открыть меню"),
        BotCommand(command="admin", description="Панель администратора"),
        BotCommand(command="cancel", description="Отменить ввод"),
    ])
    log.info("Bot started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
