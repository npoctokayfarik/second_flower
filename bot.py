import os
import asyncio
from aiohttp import web
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application


# =========================
# ENV
# =========================
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is missing")

ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
CHANNEL_ID = int(os.getenv("CHANNEL_ID", "0"))
if ADMIN_ID == 0 or CHANNEL_ID == 0:
    raise RuntimeError("ADMIN_ID or CHANNEL_ID is missing (or 0)")

# URL твоего сервиса, например: https://second-flower.onrender.com
# На Render можно задать вручную после первого деплоя
WEBHOOK_BASE_URL = os.getenv("WEBHOOK_BASE_URL", "").rstrip("/")
WEBHOOK_PATH = os.getenv("WEBHOOK_PATH", "/webhook")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")  # можно пустым, но лучше задать


# =========================
# BOT / DP
# =========================
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


# =========================
# FSM (пример)
# =========================
class UserForm(StatesGroup):
    agreeing_offer = State()
    city = State()
    address = State()
    date = State()
    amount = State()
    phone = State()
    waiting_for_photo = State()


agree_button = InlineKeyboardMarkup(
    inline_keyboard=[[InlineKeyboardButton(text="Я согласен с офертой", callback_data="agree_offer")]]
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
# HANDLERS (вставь/оставь свои)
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


@dp.callback_query(F.data.in_({"approve", "reject"}))
async def approve_reject_handler(query: CallbackQuery):
    await query.answer()

    # защита: только админ может тыкать
    if query.from_user.id != ADMIN_ID:
        await query.message.answer("Не для тебя кнопки 😄")
        return

    if not query.message or not query.message.photo:
        await query.message.answer("Не вижу фото 🤷‍♂️")
        return

    caption = query.message.caption or ""
    photo_id = query.message.photo[-1].file_id

    if query.data == "approve":
        await bot.send_photo(chat_id=CHANNEL_ID, photo=photo_id, caption=caption)
        await query.message.edit_caption(caption + "\n✅ Одобрено и опубликовано")
    else:
        await query.message.edit_caption(caption + "\n❌ Отклонено")


# =========================
# WEBHOOK APP
# =========================
async def on_startup(app: web.Application):
    # ставим webhook если известен base url
    if WEBHOOK_BASE_URL:
        webhook_url = f"{WEBHOOK_BASE_URL}{WEBHOOK_PATH}"
        await bot.set_webhook(
            url=webhook_url,
            secret_token=WEBHOOK_SECRET or None,
            drop_pending_updates=True,
        )
        print("✅ Webhook set to:", webhook_url)
    else:
        print("⚠️ WEBHOOK_BASE_URL is empty. Set it in Render env and redeploy.")


async def on_shutdown(app: web.Application):
    # можно не удалять webhook на проде, но оставим аккуратно:
    # await bot.delete_webhook()
    await bot.session.close()


def create_app() -> web.Application:
    app = web.Application()
    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)

    # healthcheck
    async def health(_):
        return web.Response(text="OK")

    app.router.add_get("/", health)

    # обработчик webhook
    SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=WEBHOOK_SECRET or None,
    ).register(app, path=WEBHOOK_PATH)

    setup_application(app, dp, bot=bot)
    return app


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    web.run_app(create_app(), host="0.0.0.0", port=port)
