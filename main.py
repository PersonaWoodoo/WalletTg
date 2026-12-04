import asyncio
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

from admin import register_admin_handlers, init_db, add_request

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = 7797287335


class RequestFlow(StatesGroup):
    waiting_for_identifier = State()


def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="Activate wallet",
            callback_data="activate"
        )]
    ])


async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN не найден в переменных Render")

    await init_db()

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    @dp.message(Command("start"))
    async def start_handler(message: Message):
        await message.answer(
            "Welcome! Choose an action:",
            reply_markup=main_menu()
        )

    @dp.callback_query(F.data == "activate")
    async def activate_handler(callback: CallbackQuery, state: FSMContext):
        await callback.answer()
        await state.set_state(RequestFlow.waiting_for_identifier)
        await callback.message.answer(
            "Send your Telegram ID or @username:"
        )

    @dp.message(RequestFlow.waiting_for_identifier)
    async def identifier_handler(message: Message, state: FSMContext):
        identifier = (message.text or "").strip()

        if not identifier or len(identifier) > 100:
            await message.answer("Invalid ID or username. Try again.")
            return

        request_id = await add_request(
            message.from_user.id,
            identifier
        )

        await state.clear()

        await message.answer(
            f"Request #{request_id} received. "
            "An administrator will review it."
        )

        try:
            await bot.send_message(
                ADMIN_ID,
                f"New request #{request_id}\n"
                f"User ID: {message.from_user.id}\n"
                f"Requested account: {identifier}"
            )
        except Exception:
            pass

    register_admin_handlers(dp, ADMIN_ID)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
