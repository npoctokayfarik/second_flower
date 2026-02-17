import os
import asyncio
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

# ------------------- ЛОГИ -------------------
logging.basicConfig(level=logging.INFO)

# ------------------- ENV -------------------
TOKEN = os.getenv("BOT_TOKEN")  # Render ENV
if not TOKEN:
    raise RuntimeError("❌ BOT_TOKEN не найден. Добавь переменную окружения BOT_TOKEN в Render.")

ADMIN_ID = int(os.getenv("ADMIN_ID", "6223307792"))
CHANNEL_ID = int(os.getenv("CHANNEL_ID", "-1003495364028"))
OFFER_URL = os.getenv("OFFER_URL", "https://telegra.ph/PUBLICHNAYA-OFERTA-SECOND-FLOWER-NUKUS-12-13")

# ------------------- BOT -------------------
bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ------------------- ХРАНИЛИЩЕ ЗАЯВОК -------------------
# request_id -> dict(user_id, file_id, caption)
requests = {}


# ------------------- STATES -------------------
class Form(StatesGroup):
    agreement = State()
    title = State()
    city = State()
    district = State()
    freshness = State()
    comment = State()
    price = State()
    contacts = State()
    photo = State()


# ------------------- /start -------------------
@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📄 Открыть оферту", url=OFFER_URL)],
        [InlineKeyboardButton(text="✅ Я согласен", callback_data="agree_offer")]
    ])

    await message.answer(
        "Перед началом ознакомьтесь с офертой и подтвердите согласие 👇",
        reply_markup=kb
    )

    await state.set_state(Form.agreement)


# ------------------- agree -------------------
@dp.callback_query(F.data == "agree_offer")
async def agree_offer(call: CallbackQuery, state: FSMContext):
    await call.answer()
    await call.message.answer("🌷 Введите название букета (например: Красивый букет):")
    await state.set_state(Form.title)


# ------------------- FORM steps -------------------
@dp.message(Form.title)
async def step_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await message.answer("Регион (город):")
    await state.set_state(Form.city)

@dp.message(Form.city)
async def step_city(message: Message, state: FSMContext):
    await state.update_data(city=message.text.strip())
    await message.answer("Район:")
    await state.set_state(Form.district)

@dp.message(Form.district)
async def step_district(message: Message, state: FSMContext):
    await state.update_data(district=message.text.strip())
    await message.answer("Свежесть (например: Сегодня):")
    await state.set_state(Form.freshness)

@dp.message(Form.freshness)
async def step_freshness(message: Message, state: FSMContext):
    await state.update_data(freshness=message.text.strip())
    await message.answer("Комментарий (например: Подарили на день рождения):")
    await state.set_state(Form.comment)

@dp.message(Form.comment)
async def step_comment(message: Message, state: FSMContext):
    await state.update_data(comment=message.text.strip())
    await message.answer("Цена (только цифры, например: 200000):")
    await state.set_state(Form.price)

@dp.message(Form.price)
async def step_price(message: Message, state: FSMContext):
    price_txt = message.text.strip().replace(" ", "")
    if not price_txt.isdigit():
        await message.answer("❗ Введите цену цифрами, например: 200000")
        return
    await state.update_data(price=price_txt)
    await message.answer("Контакты (username @... или номер +998...):")
    await state.set_state(Form.contacts)

@dp.message(Form.contacts)
async def step_contacts(message: Message, state: FSMContext):
    await state.update_data(contacts=message.text.strip())
    await message.answer("Теперь отправьте ФОТО букета 📸")
    await state.set_state(Form.photo)


# ------------------- PHOTO -------------------
@dp.message(Form.photo, F.photo)
async def step_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    file_id = message.photo[-1].file_id
    user_id = message.from_user.id

    # формат как на твоём скрине
    caption = (
        f"🌷 {data['title']}\n\n"
        f"Регион: {data['city']}\n"
        f"Район: {data['district']}\n"
        f"Свежесть: {data['freshness']}\n"
        f"Комментарий: {data['comment']}\n\n"
        f"Цена: {int(data['price']):,} сум\n"
        f"Контакты: {data['contacts']}"
    ).replace(",", " ")

    # request_id короткий (чтобы не было BUTTON_DATA_INVALID)
    request_id = f"{user_id}_{message.message_id}"

    requests[request_id] = {
        "user_id": user_id,
        "file_id": file_id,
        "caption": caption
    }

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Одобрить", callback_data=f"ok:{request_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"no:{request_id}")
        ]
    ])

    await bot.send_photo(
        chat_id=ADMIN_ID,
        photo=file_id,
        caption=caption,
        reply_markup=kb
    )

    await message.answer("⏳ Заявка отправлена на проверку администратору.")
    await state.clear()


# ------------------- ADMIN APPROVE -------------------
@dp.callback_query(F.data.startswith("ok:"))
async def admin_ok(call: CallbackQuery):
    await call.answer()

    request_id = call.data.split(":", 1)[1]
    req = requests.get(request_id)

    if not req:
        await call.answer("Заявка уже обработана или не найдена", show_alert=True)
        return

    # публикуем в канал
    await bot.send_photo(
        chat_id=CHANNEL_ID,
        photo=req["file_id"],
        caption=req["caption"]
    )

    # уведомляем пользователя
    await bot.send_message(req["user_id"], "✅ Ваша заявка одобрена и опубликована!")

    await call.message.edit_caption("✅ ОДОБРЕНО")
    requests.pop(request_id, None)


# ------------------- ADMIN REJECT -------------------
@dp.callback_query(F.data.startswith("no:"))
async def admin_no(call: CallbackQuery):
    await call.answer()

    request_id = call.data.split(":", 1)[1]
    req = requests.get(request_id)

    if req:
        await bot.send_message(req["user_id"], "❌ Заявка отклонена модератором.")
        requests.pop(request_id, None)

    await call.message.edit_caption("❌ ОТКЛОНЕНО")


# ------------------- RUN -------------------
async def main():
    logging.info("✅ BOT STARTED")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())