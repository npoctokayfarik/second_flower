import os
import asyncio
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage


# =========================
# ENV
# =========================
load_dotenv()

print("ADMIN_ID =", os.getenv("ADMIN_ID"))
print("CHANNEL_ID =", os.getenv("CHANNEL_ID"))

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is missing. Add it to environment variables.")

ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
CHANNEL_ID = int(os.getenv("CHANNEL_ID", "0"))

if ADMIN_ID == 0 or CHANNEL_ID == 0:
    raise RuntimeError("ADMIN_ID or CHANNEL_ID is missing (or 0). Check env variables.")


# =========================
# BOT / DP
# =========================
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


# =========================
# FSM
# =========================
class UserForm(StatesGroup):
    agreeing_offer = State()
    city = State()
    address = State()
    date = State()
    amount = State()
    phone = State()
    waiting_for_photo = State()


# =========================
# Keyboards
# =========================
agree_button = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="Я согласен с офертой", callback_data="agree_offer")]
    ]
)

approve_buttons = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="Одобрить ✅", callback_data="approve"),
            InlineKeyboardButton(text="Отклонить ❌", callback_data="reject"),
        ]
    ]
)


# =========================
# Handlers
# =========================
@dp.message(Command("start"))
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Прочитайте оферту:\nhttps://telegra.ph/PUBLICHNAYA-OFERTA-SECOND-FLOWER-NUKUS-12-13",
        reply_markup=agree_button,
    )
    await state.set_state(UserForm.agreeing_offer)


@dp.callback_query(F.data == "agree_offer")
async def agree_offer_handler(query: CallbackQuery, state: FSMContext):
    await query.answer()
    await query.message.answer("Введите город:")
    await state.set_state(UserForm.city)


@dp.message(UserForm.city)
async def city_handler(message: Message, state: FSMContext):
    await state.update_data(city=message.text.strip())
    await message.answer("Введите адрес📍:")
    await state.set_state(UserForm.address)


@dp.message(UserForm.address)
async def address_handler(message: Message, state: FSMContext):
    await state.update_data(address=message.text.strip())
    await message.answer("Введите дату📅:")
    await state.set_state(UserForm.date)


@dp.message(UserForm.date)
async def date_handler(message: Message, state: FSMContext):
    await state.update_data(date=message.text.strip())
    await message.answer("Введите сумму:")
    await state.set_state(UserForm.amount)


@dp.message(UserForm.amount)
async def amount_handler(message: Message, state: FSMContext):
    await state.update_data(amount=message.text.strip())
    await message.answer("Введите номер телефона:")
    await state.set_state(UserForm.phone)


@dp.message(UserForm.phone)
async def phone_handler(message: Message, state: FSMContext):
    await state.update_data(phone=message.text.strip())
    await message.answer("Теперь отправьте фото для проверки:")
    await state.set_state(UserForm.waiting_for_photo)


@dp.message(UserForm.waiting_for_photo, F.photo)
async def photo_handler(message: Message, state: FSMContext):
    data = await state.get_data()
    file_id = message.photo[-1].file_id

    username = message.from_user.username
    user_label = f"@{username}" if username else str(message.from_user.id)

    caption = (
        f"Фото от {user_label}\n"
        f"Город: {data.get('city', '-')}\n"
        f"Адрес: {data.get('address', '-')}\n"
        f"Дата: {data.get('date', '-')}\n"
        f"Сумма: {data.get('amount', '-')}\n"
        f"Телефон: {data.get('phone', '-')}"
    )

    await bot.send_photo(
        chat_id=ADMIN_ID,
        photo=file_id,
        caption=caption,
        reply_markup=approve_buttons,
    )

    await message.answer("Ваше фото отправлено на проверку администратору! ✅")
    await state.clear()


@dp.message(UserForm.waiting_for_photo)
async def photo_required(message: Message):
    # если в этом стейте отправили НЕ фото
    await message.answer("Нужно отправить именно фото 📸")


@dp.callback_query(F.data.in_({"approve", "reject"}))
async def approve_reject_handler(query: CallbackQuery):
    await query.answer()

    if not query.message or not query.message.photo:
        await query.message.answer("Не вижу фото в сообщении 🤷‍♂️")
        return

    caption = query.message.caption or ""
    photo_id = query.message.photo[-1].file_id

    if query.data == "approve":
        await bot.send_photo(chat_id=CHANNEL_ID, photo=photo_id, caption=caption)
        await query.message.edit_caption(caption + "\n✅ Одобрено и опубликовано")
    else:
        await query.message.edit_caption(caption + "\n❌ Отклонено")


# =========================
# Start
# =========================
async def main():
    # если вдруг когда-то ставил webhook — чтобы не мешал polling
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
