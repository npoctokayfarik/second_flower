import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

TOKEN = "ТВОЙ_ТОКЕН"
ADMIN_ID = 6223307792
CHANNEL_ID = -1003495364028

OFFER_LINK = "https://telegra.ph/PUBLICHNAYA-OFERTA-SECOND-FLOWER-NUKUS-12-13"

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())


# ---------- STATES ----------
class Form(StatesGroup):
    agreement = State()
    title = State()
    city = State()
    district = State()
    freshness = State()
    comment = State()
    price = State()
    phone = State()
    photo = State()


# ---------- START ----------
@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📄 Открыть оферту", url=OFFER_LINK)],
        [InlineKeyboardButton(text="✅ Я согласен", callback_data="agree")]
    ])
    await message.answer("Перед началом ознакомьтесь с офертой:", reply_markup=kb)


# ---------- AGREEMENT ----------
@dp.callback_query(F.data == "agree")
async def agree(call: CallbackQuery, state: FSMContext):
    await call.message.answer("🌷 Введите название букета:")
    await state.set_state(Form.title)
    await call.answer()


# ---------- TITLE ----------
@dp.message(Form.title)
async def title(message: Message, state: FSMContext):
    await state.update_data(title=message.text)
    await message.answer("🏙 Укажите город:")
    await state.set_state(Form.city)


# ---------- CITY ----------
@dp.message(Form.city)
async def city(message: Message, state: FSMContext):
    await state.update_data(city=message.text)
    await message.answer("📍 Укажите район:")
    await state.set_state(Form.district)


# ---------- DISTRICT ----------
@dp.message(Form.district)
async def district(message: Message, state: FSMContext):
    await state.update_data(district=message.text)
    await message.answer("📅 Свежесть (например: Сегодня):")
    await state.set_state(Form.freshness)


# ---------- FRESHNESS ----------
@dp.message(Form.freshness)
async def freshness(message: Message, state: FSMContext):
    await state.update_data(freshness=message.text)
    await message.answer("💬 Комментарий:")
    await state.set_state(Form.comment)


# ---------- COMMENT ----------
@dp.message(Form.comment)
async def comment(message: Message, state: FSMContext):
    await state.update_data(comment=message.text)
    await message.answer("💰 Цена (например: 200000):")
    await state.set_state(Form.price)


# ---------- PRICE ----------
@dp.message(Form.price)
async def price(message: Message, state: FSMContext):
    await state.update_data(price=message.text)
    await message.answer("📞 Введите номер или username (@username):")
    await state.set_state(Form.phone)


# ---------- PHONE ----------
@dp.message(Form.phone)
async def phone(message: Message, state: FSMContext):
    await state.update_data(phone=message.text)
    await message.answer("📸 Отправьте фото букета:")
    await state.set_state(Form.photo)


# ---------- PHOTO ----------
@dp.message(Form.photo, F.photo)
async def photo(message: Message, state: FSMContext):
    data = await state.get_data()

    file_id = message.photo[-1].file_id

    caption = (
        f"🌷 {data['title']}\n\n"
        f"Регион: {data['city']}\n"
        f"Район: {data['district']}\n"
        f"Свежесть: {data['freshness']}\n"
        f"Комментарий: {data['comment']}\n\n"
        f"Цена: {data['price']} сум\n"
        f"Контакты: {data['phone']}"
    )

    # Кнопки админу
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Одобрить", callback_data=f"ok:{message.from_user.id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"no:{message.from_user.id}")
        ]
    ])

    # отправка админу
    await bot.send_photo(
        chat_id=ADMIN_ID,
        photo=file_id,
        caption=caption,
        reply_markup=kb
    )

    await message.answer("⏳ Заявка отправлена на проверку")
    await state.clear()


# ---------- APPROVE ----------
@dp.callback_query(F.data.startswith("ok:"))
async def approve(call: CallbackQuery):
    user_id = int(call.data.split(":")[1])

    # пересылаем в канал
    await bot.copy_message(
        chat_id=CHANNEL_ID,
        from_chat_id=call.message.chat.id,
        message_id=call.message.message_id
    )

    await bot.send_message(user_id, "✅ Ваш букет опубликован!")
    await call.answer("Опубликовано")


# ---------- REJECT ----------
@dp.callback_query(F.data.startswith("no:"))
async def reject(call: CallbackQuery):
    user_id = int(call.data.split(":")[1])

    await bot.send_message(user_id, "❌ Заявка отклонена")
    await call.answer("Отклонено")


# ---------- RUN ----------
async def main():
    print("BOT STARTED")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())