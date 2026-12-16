import asyncio
import json
import os
import time
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from aiogram.filters import Command
from aiogram.enums import ParseMode

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN не задан")

MY_USERNAME = "delicotezx"
CHANNEL_ID = "@teamdelicotezx"

CREATOR_USERNAMES = {"listapadov", "delicotezx", "psusc"}
SKIP_SUB_USERNAMES = {"listapadov", "delicotezx", "psusc"}

USERS_FILE = "users.json"
STATE_FILE = "state.json"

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


def load_state() -> dict:
    if not os.path.exists(STATE_FILE):
        return {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state: dict):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def shift_subscriptions_on_startup(users: dict):
    state = load_state()
    now = int(time.time())
    last_start = state.get("last_bot_start_ts")
    if last_start is not None:
        downtime = now - last_start
        if downtime > 0:
            for uid, u in users.items():
                until = u.get("sub_until_ts")
                if until is not None:
                    u["sub_until_ts"] = until + downtime
    state["last_bot_start_ts"] = now
    save_state(state)
    save_users(users)


def get_user(users: dict, uid: str, username: str | None = None) -> dict:
    if uid not in users:
        users[uid] = {
            "subscription": None,
            "sub_until_ts": None,
            "lots_today": 0,
            "last_reset_ts": int(time.time()),
            "username": username or "",
            "can_choose_username": False,
            "last_seen_ts": int(time.time()),
            "referred_by": None,
            "ref_count": 0,
            "bonus_lots": 0,
            "started": False,
            "subscribed": False,
            "join_request_pending": False,
            "blocked": False,
        }
    else:
        if username:
            users[uid]["username"] = username
        users[uid].setdefault("can_choose_username", False)
        users[uid].setdefault("sub_until_ts", None)
        users[uid].setdefault("last_seen_ts", int(time.time()))
        users[uid].setdefault("referred_by", None)
        users[uid].setdefault("ref_count", 0)
        users[uid].setdefault("bonus_lots", 0)
        users[uid].setdefault("started", False)
        users[uid].setdefault("subscribed", False)
        users[uid].setdefault("join_request_pending", False)
        users[uid].setdefault("blocked", False)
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


def check_sub_expiry(user: dict):
    now = int(time.time())
    last_seen = user.get("last_seen_ts")
    if last_seen is not None and now - last_seen > 60:
        until = user.get("sub_until_ts")
        if until is not None:
            user["sub_until_ts"] = until + (now - last_seen)
    user["last_seen_ts"] = now

    until = user.get("sub_until_ts")
    if until is not None and now >= until:
        user["subscription"] = None
        user["sub_until_ts"] = None


def is_creator(message: Message) -> bool:
    if not message.from_user or not message.from_user.username:
        return False
    return message.from_user.username.lower() in CREATOR_USERNAMES


def get_subscription(users: dict, message: Message) -> str | None:
    if is_creator(message):
        return "admin"
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    check_sub_expiry(user)
    return user.get("subscription")


def has_admin_access(users: dict, message: Message) -> bool:
    if is_creator(message):
        return True
    return get_subscription(users, message) == "admin"


def can_choose_username(users: dict, message: Message) -> bool:
    if is_creator(message):
        return True
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    return bool(user.get("can_choose_username"))


# ---------- проверка подписки на канал ----------

def subscribe_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="📢 Подписаться на канал",
            url=f"https://t.me/{CHANNEL_ID.lstrip('@')}"
        )],
        [InlineKeyboardButton(
            text="✅ Я подписался",
            callback_data="check_sub"
        )],
    ])


async def is_subscribed(uid: int) -> bool:
    try:
        member = await bot.get_chat_member(CHANNEL_ID, uid)
        return member.status in ("member", "administrator", "creator")
    except Exception as e:
        print(f"Не удалось проверить подписку на канал: {e}")
        return False


async def require_subscription(message: Message) -> bool:
    uid = message.from_user.id
    users = load_users()
    user = get_user(users, str(uid), message.from_user.username)

    if user.get("blocked"):
        await message.answer("❌ Вы заблокированы в этом боте.")
        return False

    if message.from_user and message.from_user.username:
        if message.from_user.username.lower() in SKIP_SUB_USERNAMES:
            return True

    if is_creator(message):
        return True

    if user.get("subscribed"):
        return True

    if user.get("join_request_pending"):
        return True

    try:
        member = await bot.get_chat_member(CHANNEL_ID, uid)
        if member.status in ("member", "administrator", "creator"):
            user["subscribed"] = True
            save_users(users)
            return True
        else:
            user["subscribed"] = False
            user["join_request_pending"] = False
            save_users(users)
    except Exception as e:
        print(f"Не удалось проверить подписку: {e}")

    await message.answer(
        "📢 <b>Для продолжения подпишитесь на канал</b>\n\n"
        f"Подпишитесь на канал, затем нажмите «Я подписался».",
        reply_markup=subscribe_kb()
    )
    return False


# ---------- парсинг времени ----------

def parse_duration(text: str) -> int | None:
    text = text.strip().lower()
    if not text:
        return None
    unit = text[-1]
    num_str = text[:-1]
    try:
        num = int(num_str)
    except ValueError:
        return None
    if num <= 0:
        return None
    if unit == "m":
        return num * 60
    if unit == "h":
        return num * 3600
    if unit == "d":
        return num * 86400
    return None


def format_duration(seconds: int) -> str:
    if seconds % 86400 == 0:
        return f"{seconds // 86400} дн."
    if seconds % 3600 == 0:
        return f"{seconds // 3600} ч."
    if seconds % 60 == 0:
        return f"{seconds // 60} мин."
    return f"{seconds} сек."


# ---------- форматирование ----------

def format_price(price: float) -> str:
    if price.is_integer():
        return f"{int(price):,}".replace(",", ".")
    return f"{price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def currency_icon(currency: str) -> str:
    return "⭐" if currency == "stars" else "💎"


def offer_text(price: float, currency: str, lang: str, link: str, buyer_username: str) -> str:
    price_str = format_price(price)
    icon = currency_icon(currency)
    buyer_link = f'<a href="tg://send_gift?to={buyer_username}">@{buyer_username}</a>'

    if lang == "RU":
        return (
            f"👤 Пользователь {buyer_link} хочет купить ваш подарок\n\n"
            f"🔗 {link}\n"
            f"💰 За <b>{price_str} {icon}</b>\n\n"
            f"⚡ Звёзды начисляются автоматически после отправки подарка.\n\n"
            f"👇 Нажмите «Принять», чтобы отправить подарок покупателю."
        )

    return (
        f"👤 User {buyer_link} wants to buy your gift\n\n"
        f"🔗 {link}\n"
        f"💰 For <b>{price_str} {icon}</b>\n\n"
        f"⚡ Stars are credited automatically after the gift is sent.\n\n"
        f"👇 Press «Accept» to send the gift to the buyer."
    )


def offer_kb(buyer_username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="❌ Отменить",
                url="https://t.me/delicotezx"
            ),
            InlineKeyboardButton(
                text="✅ Принять",
                url=f"tg://send_gift?to={buyer_username}"
            ),
        ]
    ])


# ---------- команды ----------

@dp.chat_join_request()
async def on_join_request(request):
    users = load_users()
    uid = str(request.from_user.id)
    user = get_user(users, uid, request.from_user.username)
    user["join_request_pending"] = True
    save_users(users)

    try:
        await bot.send_message(
            int(uid),
            "📨 Заявка в канал отправлена. Доступ к боту открыт."
        )
    except Exception:
        pass


@dp.message(Command("start"))
async def cmd_start(message: Message):
    users = load_users()
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)

    args = message.text.split(maxsplit=1)
    if len(args) == 2 and args[1].startswith("ref_"):
        ref_id = args[1][4:]
        if ref_id != uid and ref_id in users:
            if user.get("referred_by") is None:
                user["referred_by"] = ref_id
                ref_user = users[ref_id]
                ref_user["ref_count"] = ref_user.get("ref_count", 0) + 1
                if ref_user["ref_count"] % 2 == 0:
                    ref_user["bonus_lots"] = ref_user.get("bonus_lots", 0) + 1
                    try:
                        await bot.send_message(
                            int(ref_id),
                            "🎁 По вашей ссылке зашли 2 друга — вам начислен <b>1 бонусный оффер</b>!"
                        )
                    except Exception:
                        pass

    user["started"] = True
    save_users(users)

    if not await require_subscription(message):
        return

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


@dp.callback_query(lambda c: c.data == "check_sub")
async def cb_check_sub(callback: CallbackQuery):
    uid = callback.from_user.id
    username = (callback.from_user.username or "").lower()
    users = load_users()
    user = get_user(users, str(uid), callback.from_user.username)

    if user.get("blocked"):
        await callback.answer("Вы заблокированы.", show_alert=True)
        return

    if username in SKIP_SUB_USERNAMES:
        user["subscribed"] = True
        save_users(users)
        await callback.message.edit_text(
            "✅ Доступ открыт.\n\nПрофиль: /myprofile"
        )
        await callback.answer("Готово")
        return

    if user.get("join_request_pending"):
        user["subscribed"] = True
        save_users(users)
        await callback.message.edit_text(
            "✅ Заявка засчитана. Доступ открыт.\n\nПрофиль: /myprofile"
        )
        await callback.answer("Готово")
        return

    try:
        member = await bot.get_chat_member(CHANNEL_ID, uid)
        if member.status in ("member", "administrator", "creator"):
            user["subscribed"] = True
            save_users(users)
            await callback.message.edit_text(
                "✅ Подписка подтверждена. Доступ открыт.\n\nПрофиль: /myprofile"
            )
            await callback.answer("Готово")
            return
    except Exception as e:
        print(f"Ошибка проверки: {e}")

    await callback.answer("Вы ещё не подписались на канал.", show_alert=True)


@dp.message(Command("myprofile"))
async def cmd_myprofile(message: Message):
    if not await require_subscription(message):
        return

    users = load_users()
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    reset_if_new_day(user)

    if is_creator(message):
        user["subscription"] = "admin"

    check_sub_expiry(user)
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
        until = user.get("sub_until_ts")
        if until is not None:
            left = max(0, until - int(time.time()))
            sub_text += f"\n⏳ Осталось: {format_duration(left)}"

    prava_text = ""
    if can_choose_username(users, message):
        prava_text = "\n\n🔑 Право указывать юзернейм: <b>есть</b>"

    bot_username = (await bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{uid}"
    ref_text = (
        f"\n\n🎁 <b>Реферальная программа</b>\n"
        f"За каждые 2 друга — 1 бесплатный оффер.\n"
        f"Приглашено: <b>{user.get('ref_count', 0)}</b>\n"
        f"Бонусных офферов: <b>{user.get('bonus_lots', 0)}</b>\n"
        f"Ссылка: {ref_link}"
    )

    admin_block = ""
    if has_admin_access(users, message):
        admin_block = (
            f"\n\n🛠 <b>Админ-команды</b>\n"
            f"• /give donate vip|premium|ultra|admin username — выдать подписку\n"
        )
        if is_creator(message):
            admin_block += (
                f"• /give tempdonate username vip|premium|ultra 2h — временная подписка\n"
                f"• /give prava username — выдать право указывать юзернейм\n"
                f"• /take username — снять подписку (только создатели)\n"
                f"• /take prava username — снять право (только создатели)\n"
                f"• /block username — заблокировать навсегда\n"
                f"• /unblock username / /unban username — разблокировать\n"
                f"• /stats — количество пользователей\n"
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
        f"{sub_text}"
        f"{prava_text}"
        f"{ref_text}\n\n"
        f"📊 Лотов сегодня: {user['lots_today']}\n\n"
        f"💳 По вопросам подписки — @{MY_USERNAME}"
        f"{admin_block}"
    )


@dp.message(Command("block"))
async def cmd_block(message: Message):
    if not is_creator(message):
        await message.answer("Нет доступа. Блокировать могут только создатели.")
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Формат: <code>/block username</code>")
        return

    username = parts[1].lstrip("@").strip().lower()

    users = load_users()
    found_uid = None
    for uid, u in users.items():
        if u.get("username", "").lower() == username:
            found_uid = uid
            break

    if not found_uid:
        await message.answer(f"Пользователь @{username} не найден в базе.")
        return

    user = users[found_uid]
    user["blocked"] = True
    save_users(users)

    await message.answer(f"⛔ Пользователь @{username} заблокирован навсегда.")

    try:
        await bot.send_message(
            int(found_uid),
            "⛔ Вы заблокированы в боте и больше не можете им пользоваться."
        )
    except Exception:
        pass


@dp.message(Command("unblock", "unban"))
async def cmd_unblock(message: Message):
    if not is_creator(message):
        await message.answer("Нет доступа. Разблокировать могут только создатели.")
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Формат: <code>/unblock username</code>")
        return

    username = parts[1].lstrip("@").strip().lower()

    users = load_users()
    found_uid = None
    for uid, u in users.items():
        if u.get("username", "").lower() == username:
            found_uid = uid
            break

    if not found_uid:
        await message.answer(f"Пользователь @{username} не найден в базе.")
        return

    user = users[found_uid]
    user["blocked"] = False
    save_users(users)

    await message.answer(f"✅ Пользователь @{username} разблокирован.")

    try:
        await bot.send_message(
            int(found_uid),
            "✅ Вы разблокированы в боте."
        )
    except Exception:
        pass


@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    if not is_creator(message):
        await message.answer("Нет доступа.")
        return

    users = load_users()
    total = len(users)
    started = sum(1 for u in users.values() if u.get("started"))
    active_subs = sum(1 for u in users.values() if u.get("subscription"))
    blocked = sum(1 for u in users.values() if u.get("blocked"))

    lines = [
        f"👥 Всего в базе: <b>{total}</b>",
        f"✅ Нажали /start: <b>{started}</b>",
        f"💳 С подпиской: <b>{active_subs}</b>",
        f"⛔ Заблокировано: <b>{blocked}</b>",
        "",
        "👤 Пользователи:",
    ]
    for uid, u in users.items():
        uname = u.get("username") or "—"
        sub = u.get("subscription") or "нет"
        st = "✅" if u.get("started") else "—"
        bl = " ⛔" if u.get("blocked") else ""
        lines.append(f"{st} @{uname} — {sub}{bl}")

    await message.answer(
        "📊 <b>Статистика</b>\n\n" + "\n".join(lines)
    )


@dp.message(Command("subs"))
async def cmd_subs(message: Message):
    if not await require_subscription(message):
        return

    users = load_users()
    if not has_admin_access(users, message):
        await message.answer("Нет доступа.")
        return

    if not users:
        await message.answer("Пользователей пока нет.")
        return

    lines = []
    for uid, u in users.items():
        check_sub_expiry(u)
        sub = u.get("subscription") or "нет"
        uname = u.get("username") or "—"
        prava = " +право" if u.get("can_choose_username") else ""
        until = u.get("sub_until_ts")
        if sub != "нет" and until is not None:
            left = max(0, until - int(time.time()))
            sub += f" ({format_duration(left)})"
        lines.append(f"@{uname} — {sub}{prava}")

    save_users(users)
    await message.answer(
        "📋 <b>Подписки пользователей</b>\n\n" + "\n".join(lines)
    )


@dp.message(Command("give"))
async def cmd_give(message: Message):
    if not await require_subscription(message):
        return

    users = load_users()
    if not has_admin_access(users, message):
        await message.answer("Нет доступа. Выдавать подписку может только ADMIN.")
        return

    parts = message.text.split(maxsplit=4)

    if len(parts) < 3:
        await message.answer(
            "Формат:\n"
            "<code>/give donate vip|premium|ultra|admin username</code>\n"
            "<code>/give tempdonate username vip|premium|ultra 2h</code>\n"
            "<code>/give prava username</code>"
        )
        return

    action = parts[1].lower()

    if action == "prava":
        if not is_creator(message):
            await message.answer("Нет доступа. Выдавать право могут только создатели.")
            return

        if len(parts) < 3:
            await message.answer("Формат: <code>/give prava username</code>")
            return

        username = parts[2].lstrip("@").strip()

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
        user["can_choose_username"] = True
        save_users(users)

        await message.answer(
            f"✅ Пользователю @{username} выдано право указывать юзернейм."
        )

        try:
            await bot.send_message(
                int(found_uid),
                "🔑 Вам выдано право указывать юзернейм в /buy.\n\n"
                "Теперь вы можете создавать офферы на любой юзернейм."
            )
        except Exception:
            pass
        return

    if action == "tempdonate":
        if not is_creator(message):
            await message.answer("Нет доступа. Временные подписки могут выдавать только создатели.")
            return

        args = parts[2:]
        if len(args) < 3:
            await message.answer(
                "Формат: <code>/give tempdonate username vip|premium|ultra 2h</code>\n"
                "Можно в любом порядке: username, подписка, время."
            )
            return

        username = None
        sub = None
        seconds = None

        for a in args:
            low = a.lower().lstrip("@")
            if low in ("vip", "premium", "ultra", "admin") and sub is None:
                sub = low
                continue
            parsed = parse_duration(a)
            if parsed is not None and seconds is None:
                seconds = parsed
                continue
            if username is None:
                username = a.lstrip("@").strip()

        if not username or not sub or not seconds:
            await message.answer(
                "Не удалось разобрать команду.\n"
                "Формат: <code>/give tempdonate username vip|premium|ultra 2h</code>\n"
                "Единицы: m — минуты, h — часы, d — сутки"
            )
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
        user["sub_until_ts"] = int(time.time()) + seconds
        save_users(users)

        s = SUBSCRIPTIONS[sub]
        await message.answer(
            f"✅ Пользователю @{username} выдана временная подписка "
            f"<b>{s['title']}</b> на {format_duration(seconds)}."
        )

        try:
            await bot.send_message(
                int(found_uid),
                f"✅ Вам выдан <b>{s['title']}</b> на {format_duration(seconds)}!\n\n"
                f"💰 Стоимость: {s['price']}\n"
                f"📦 {s['desc']}\n\n"
                f"Проверить профиль: /myprofile"
            )
        except Exception:
            pass
        return

    if action != "donate" or len(parts) < 4:
        await message.answer(
            "Формат:\n"
            "<code>/give donate vip|premium|ultra|admin username</code>\n"
            "<code>/give tempdonate username vip|premium|ultra 2h</code>\n"
            "<code>/give prava username</code>"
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
    user["sub_until_ts"] = None
    save_users(users)

    await message.answer(
        f"✅ Пользователю @{username} выдана подписка <b>{SUBSCRIPTIONS[sub]['title']}</b> навсегда."
    )

    try:
        s = SUBSCRIPTIONS[sub]
        await bot.send_message(
            int(found_uid),
            f"✅ Вам выдана подписка <b>{s['title']}</b> навсегда!\n\n"
            f"💰 Стоимость: {s['price']}\n"
            f"📦 {s['desc']}\n\n"
            f"Проверить профиль: /myprofile"
        )
    except Exception:
        pass


@dp.message(Command("take"))
async def cmd_take(message: Message):
    if not await require_subscription(message):
        return

    users = load_users()
    if not is_creator(message):
        await message.answer("Нет доступа. Снимать подписку могут только создатели.")
        return

    parts = message.text.split()

    if len(parts) >= 3 and parts[1].lower() == "prava":
        username = parts[2].lstrip("@").strip()

        found_uid = None
        for uid, u in users.items():
            if u.get("username", "").lower() == username.lower():
                found_uid = uid
                break

        if not found_uid:
            await message.answer(f"Пользователь @{username} не найден в базе.")
            return

        user = users[found_uid]
        if not user.get("can_choose_username"):
            await message.answer(f"У пользователя @{username} и так нет этого права.")
            return

        user["can_choose_username"] = False
        save_users(users)

        await message.answer(f"✅ У пользователя @{username} снято право указывать юзернейм.")

        try:
            await bot.send_message(
                int(found_uid),
                "⚠️ У вас снято право указывать юзернейм в /buy.\n\n"
                "Теперь офферы будут вести на @delicotezx."
            )
        except Exception:
            pass
        return

    if len(parts) < 2:
        await message.answer(
            "Формат:\n<code>/take username</code>\n<code>/take prava username</code>"
        )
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
    user["sub_until_ts"] = None
    save_users(users)

    await message.answer(f"✅ У пользователя @{username} подписка снята.")

    try:
        await bot.send_message(
            int(found_uid),
            "⚠️ Ваша подписка была снята.\n\n"
            "По вопросам подписки — @delicotezx"
        )
    except Exception:
        pass


@dp.message(Command("buy"))
async def cmd_buy(message: Message):
    if not await require_subscription(message):
        return

    users = load_users()
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    reset_if_new_day(user)

    if is_creator(message):
        user["subscription"] = "admin"

    check_sub_expiry(user)
    save_users(users)

    sub = get_subscription(users, message)
    if not sub:
        await message.answer(
            "❌ У вас нет подписки.\n\n"
            f"По вопросам подписки — @{MY_USERNAME}"
        )
        return

    s = SUBSCRIPTIONS[sub]
    limit = s["limit"]

    bonus = user.get("bonus_lots", 0)
    if limit is not None and user["lots_today"] >= limit:
        if bonus > 0:
            user["bonus_lots"] = bonus - 1
            save_users(users)
        else:
            await message.answer(
                f"⚠️ Лимит лотов на сегодня
