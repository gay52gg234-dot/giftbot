import asyncio
import json
import os
import time
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.filters import Command
from aiogram.enums import ParseMode

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN не задан")

MY_USERNAME = "delicotezx"
CREATOR_USERNAMES = {"listapadov", "delicotezx"}

USERS_FILE = "users.json"

SUBSCRIPTIONS = {
    "vip": {
        "title": "VIP",
        "price": "350 ₽",
        "limit": 3,
        "desc": "3 лота в день.",
    },
    "premium": {
        "title": "PREMIUM",
        "price": "1000 ₽",
        "limit": 7,
        "desc": "7 лотов в день.",
    },
    "ultra": {
        "title": "ULTRA",
        "price": "3000 ₽",
        "limit": None,
        "desc": "Безлимитное количество лотов.",
    },
    "admin": {
        "title": "ADMIN",
        "price": "10 000 ₽",
        "limit": None,
        "desc": "Полный безлимит запросов, доступ к выдаче доната и админ-командам.",
    },
}

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()


# ---------- хранилище ----------

def load_users() -> dict:
    if not os.path.exists(USERS_FILE):
        return {}
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_users(users: dict):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)


def get_user(users: dict, uid: str, username: str | None = None) -> dict:
    if uid not in users:
        users[uid] = {
            "subscription": None,
            "lots_today": 0,
            "last_reset_ts": int(time.time()),
            "username": username or "",
        }
    elif username:
        users[uid]["username"] = username
    return users[uid]


def reset_if_new_day(user: dict):
    now = int(time.time())
    last = user.get("last_reset_ts")
    if last is None:
        user["last_reset_ts"] = now
        user["lots_today"] = 0
    elif now - last >= 86400:
        user["lots_today"] = 0
        user["last_reset_ts"] = now


def is_creator(message: Message) -> bool:
    if not message.from_user or not message.from_user.username:
        return False
    return message.from_user.username.lower() in CREATOR_USERNAMES


def get_subscription(users: dict, message: Message) -> str | None:
    if is_creator(message):
        return "admin"
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    return user.get("subscription")


def has_admin_access(users: dict, message: Message) -> bool:
    if is_creator(message):
        return True
    return get_subscription(users, message) == "admin"


# ---------- форматирование ----------

def format_price(price: float) -> str:
    if price.is_integer():
        return f"{int(price):,}".replace(",", ".")
    return f"{price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def currency_icon(currency: str) -> str:
    return "⭐" if currency == "stars" else "💎"


def offer_text(price: float, currency: str, lang: str, link: str, username: str) -> str:
    price_str = format_price(price)
    icon = currency_icon(currency)
    user_link = f'<a href="tg://send_gift?to={username}">@{username}</a>'

    if lang == "RU":
        return (
            f"🎁 <b>Предложение по подарку</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 <b>Покупатель:</b> {user_link}\n"
            f"🔗 <b>Подарок:</b> {link}\n"
            f"💰 <b>Цена:</b> {price_str} {icon}\n\n"
            f"<b>Что нужно сделать</b>\n"
            f"1. Нажми «Отправить подарок» — откроется экран передачи.\n"
            f"2. Отправь подарок покупателю @{username}.\n"
            f"3. После доставки оплата {price_str} {icon} начисляется автоматически "
            f"через подключённый сервис.\n\n"
            f"<b>Почему это выгодно</b>\n"
            f"• Покупатель уже подтвердил сделку.\n"
            f"• Оплата уходит сразу после доставки подарка — ждать не нужно.\n"
            f"• Никаких посредников, всё напрямую через Telegram.\n"
            f"• Если подарок не дойдёт — оплата не спишется.\n\n"
            f"👇 Нажми <b>«Отправить подарок»</b>, чтобы завершить сделку."
        )

    return (
        f"🎁 <b>Gift offer</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 <b>Buyer:</b> {user_link}\n"
        f"🔗 <b>Gift:</b> {link}\n"
        f"💰 <b>Price:</b> {price_str} {icon}\n\n"
        f"<b>What to do</b>\n"
        f"1. Press «Send gift» — the transfer screen will open.\n"
        f"2. Send the gift to the buyer @{username}.\n"
        f"3. After delivery, payment {price_str} {icon} is credited automatically "
        f"via the connected service.\n\n"
        f"<b>Why this is good for you</b>\n"
        f"• The buyer has already confirmed the deal.\n"
        f"• Payment is sent right after the gift is delivered — no waiting.\n"
        f"• No middlemen, everything directly through Telegram.\n"
        f"• If the gift doesn't arrive, the payment is not charged.\n\n"
        f"👇 Press <b>«Send gift»</b> to complete the deal."
    )


def offer_kb(username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="📤 Отправить подарок",
            url=f"tg://send_gift?to={username}"
        )]
    ])


# ---------- команды ----------

@dp.message(Command("start"))
async def cmd_start(message: Message):
    users = load_users()
    uid = str(message.from_user.id)
    get_user(users, uid, message.from_user.username)
    save_users(users)

    await message.answer(
        "Привет. Это бот для сделок с подарками.\n\n"
        "Здесь всё просто: продавец отправляет подарок покупателю, "
        "покупатель получает его, а оплата начисляется автоматически "
        "через подключённый сервис.\n\n"
        "Бот не хранит подарки и не вмешивается в передачу — "
        "только помогает оформить сделку.\n\n"
        "Профиль и подписка: /myprofile\n"
        "Если что-то пошло не так — напиши покупателю."
    )


@dp.message(Command("myprofile"))
async def cmd_myprofile(message: Message):
    users = load_users()
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    reset_if_new_day(user)

    if is_creator(message):
        user["subscription"] = "admin"

    save_users(users)

    sub = get_subscription(users, message)
    if not sub:
        sub_text = "❌ У вас нет подписки."
    else:
        s = SUBSCRIPTIONS[sub]
        sub_text = (
            f"✅ <b>{s['title']}</b>\n"
            f"💰 Стоимость: {s['price']}\n"
            f"📦 {s['desc']}"
        )

    admin_block = ""
    if has_admin_access(users, message):
        admin_block = (
            f"\n\n🛠 <b>Админ-команды</b>\n"
            f"• /give donate vip|premium|ultra|admin username — выдать подписку\n"
        )
        if is_creator(message):
            admin_block += (
                f"• /take username — снять подписку (только создатели)\n"
            )
        admin_block += (
            f"• /subs — список всех подписок\n"
            f"• /buy ссылка цена stars|gram RU|EN [@username] — создать оффер"
        )

    await message.answer(
        f"👤 <b>Профиль</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"ID: <code>{uid}</code>\n"
        f"Имя: {message.from_user.full_name}\n"
        f"Юзернейм: @{message.from_user.username or '—'}\n\n"
        f"📋 <b>Подписка</b>\n"
        f"{sub_text}\n\n"
        f"📊 Лотов сегодня: {user['lots_today']}\n\n"
        f"💳 По вопросам подписки — @{MY_USERNAME}"
        f"{admin_block}"
    )


@dp.message(Command("subs"))
async def cmd_subs(message: Message):
    users = load_users()
    if not has_admin_access(users, message):
        await message.answer("Нет доступа.")
        return

    if not users:
        await message.answer("Пользователей пока нет.")
        return

    lines = []
    for uid, u in users.items():
        sub = u.get("subscription") or "нет"
        uname = u.get("username") or "—"
        lines.append(f"@{uname} — {sub}")

    await message.answer(
        "📋 <b>Подписки пользователей</b>\n\n" + "\n".join(lines)
    )


@dp.message(Command("give"))
async def cmd_give(message: Message):
    users = load_users()
    if not has_admin_access(users, message):
        await message.answer("Нет доступа. Выдавать подписку может только ADMIN.")
        return

    parts = message.text.split(maxsplit=3)
    if len(parts) < 4 or parts[1].lower() != "donate":
        await message.answer(
            "Формат: <code>/give donate vip|premium|ultra|admin username</code>"
        )
        return

    sub = parts[2].lower()
    username = parts[3].lstrip("@").strip()

    if sub not in ("vip", "premium", "ultra", "admin"):
        await message.answer("Подписка должна быть: vip, premium, ultra или admin.")
        return

    found_uid = None
    for uid, u in users.items():
        if u.get("username", "").lower() == username.lower():
            found_uid = uid
            break

    if not found_uid:
        await message.answer(
            f"Пользователь @{username} не найден в базе. "
            f"Он должен сначала написать боту /start или /myprofile."
        )
        return

    user = users[found_uid]
    user["subscription"] = sub
    save_users(users)

    await message.answer(
        f"✅ Пользователю @{username} выдана подписка <b>{SUBSCRIPTIONS[sub]['title']}</b>."
    )


@dp.message(Command("take"))
async def cmd_take(message: Message):
    users = load_users()
    if not is_creator(message):
        await message.answer("Нет доступа. Снимать подписку могут только создатели.")
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.answer("Формат: <code>/take username</code>")
        return

    username = parts[-1].lstrip("@").strip()

    if username.lower() in CREATOR_USERNAMES:
        await message.answer(
            f"❌ С создателя @{username} нельзя снять подписку."
        )
        return

    found_uid = None
    for uid, u in users.items():
        if u.get("username", "").lower() == username.lower():
            found_uid = uid
            break

    if not found_uid:
        await message.answer(f"Пользователь @{username} не найден в базе.")
        return

    user = users[found_uid]
    if not user.get("subscription"):
        await message.answer(f"У пользователя @{username} и так нет подписки.")
        return

    user["subscription"] = None
    save_users(users)

    await message.answer(f"✅ У пользователя @{username} подписка снята.")


@dp.message(Command("buy"))
async def cmd_buy(message: Message):
    users = load_users()
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    reset_if_new_day(user)

    if is_creator(message):
        user["subscription"] = "admin"

    save_users(users)

    sub = get_subscription(users, message)
    if not sub:
        await message.answer(
            "❌ У вас нет подписки.\n\n"
            f"По вопросам подписки — @{MY_USERNAME}"
        )
        return

    s = SUBSCRIPTIONS[sub]
    if s["limit"] is not None and user["lots_today"] >= s["limit"]:
        await message.answer(
            f"⚠️ Лимит лотов на сегодня исчерпан ({s['limit']} в день).\n\n"
            f"Хочешь больше — оформи подписку выше или подожди до завтра."
        )
        return

    parts = message.text.split(maxsplit=5)

    if len(parts) < 5:
        await message.answer(
            "Формат: <code>/buy ссылка цена stars|gram RU|EN</code>\n"
            "Пример: <code>/buy https://t.me/nft/SharpTongue-3810 25000 stars RU</code>"
        )
        return

    _, link, price_str, currency, lang = parts[:5]
    target_username = parts[5].lstrip("@").strip() if len(parts) == 6 else None

    currency = currency.lower()
    lang = lang.upper()

    if currency not in ("stars", "gram") or lang not in ("RU", "EN"):
        await message.answer("Валюта: stars|gram, язык: RU|EN")
        return

    try:
        price = float(price_str)
    except ValueError:
        await message.answer("Цена должна быть числом.")
        return

    # логика выбора юзернейма
    if is_creator(message):
        # создатели могут указать любой юзернейм; если не указали — свой
        final_username = target_username or message.from_user.username
        if not final_username:
            await message.answer(
                "⚠️ У тебя не установлен юзернейм в Telegram."
            )
            return
    else:
        # обычные пользователи — всегда на @delicotezx
        final_username = MY_USERNAME

    user["lots_today"] += 1
    save_users(users)

    await message.answer(
        offer_text(price, currency, lang, link, final_username),
        reply_markup=offer_kb(final_username)
    )


@dp.message()
async def echo(message: Message):
    users = load_users()
    uid = str(message.from_user.id)
    get_user(users, uid, message.from_user.username)
    save_users(users)

    await message.answer(
        "Я бот для сделок. Если у тебя есть предложение — открой его и нажми кнопку.\n"
        "Профиль: /myprofile"
    )


async def main():
    while True:
        try:
            await dp.start_polling(bot)
        except Exception as e:
            print(f"Ошибка запуска: {e}. Ждём 6 часов...")
            await asyncio.sleep(6 * 60 * 60)


if __name__ == "__main__":
    asyncio.run(main())
