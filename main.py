import asyncio
import os
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

from admin import init_db, add_request, register_admin_handlers

logging.basicConfig(level=logging.INFO)

# ✅ Токен и админ ID берутся из переменных окружения
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "7797287335"))


class RequestFlow(StatesGroup):
    waiting_for_identifier = State()


def menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Activate wallet", callback_data="activate")]
    ])


async def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN не задан. Укажите его в переменных окружения Bothost "
            "или запустите: BOT_TOKEN=ваш_токен python main.py"
        )

    await init_db()
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    @dp.message(Command("start"))
    async def start(message: Message):
        await message.answer(
            "Welcome! This bot accepts wallet activation requests for review. "
            "It does not activate a wallet automatically.",
            reply_markup=menu()
        )

    @dp.callback_query(F.data == "activate")
    async def activate(callback: CallbackQuery, state: FSMContext):
        await callback.answer()
        await state.set_state(RequestFlow.waiting_for_identifier)
        await callback.message.answer("Send your Telegram ID or @username:")

    @dp.message(RequestFlow.waiting_for_identifier)
    async def receive_identifier(message: Message, state: FSMContext):
        identifier = (message.text or "").strip()
        if not identifier or len(identifier) > 100:
            await message.answer("Please send a valid Telegram ID or @username.")
            return

        request_id = await add_request(message.from_user.id, identifier)
        await state.clear()
        await message.answer(
            f"Request #{request_id} received. An administrator will review it. "
            "Your wallet has not been activated."
        )
        try:
            await bot.send_message(
                ADMIN_ID,
                f"New wallet request #{request_id}\n"
                f"From: {message.from_user.id}\n"
                f"Requested account: {identifier}"
            )
        except Exception as e:
            logging.warning(f"Не удалось отправить уведомление админу: {e}")

    register_admin_handlers(dp, ADMIN_ID)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
