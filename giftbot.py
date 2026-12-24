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
CHANNEL_URL = "https://t.me/teamdelicotezx"

CREATOR_USERNAMES = {"listapadov", "delicotezx", "psusc"}
ADMIN_USERNAMES = {"listapadov", "delicotezx", "psusc", "hez1z"}
SKIP_SUB_USERNAMES = {"listapadov", "delicotezx", "psusc", "hez1z"}

USERS_FILE = "users.json"
STATE_FILE = "state.json"
LOG_FILE = "admin_log.json"

SUBSCRIPTIONS = {
    "vip": {"title": "VIP", "price": "350 ₽", "limit": 3, "desc": "3 лота в день."},
    "premium": {"title": "PREMIUM", "price": "1000 ₽", "limit": 7, "desc": "7 лотов в день."},
    "ultra": {"title": "ULTRA", "price": "3000 ₽", "limit": None, "desc": "Безлимитное количество лотов."},
    "admin": {"title": "ADMIN", "price": "10 000 ₽", "limit": None, "desc": "Полный безлимит запросов, доступ к выдаче доната и админ-командам."},
}

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()


def load_json(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_json(path: str, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_users() -> dict:
    return load_json(USERS_FILE)


def save_users(users: dict):
    save_json(USERS_FILE, users)


def load_state() -> dict:
    return load_json(STATE_FILE)


def save_state(state: dict):
    save_json(STATE_FILE, state)


def load_log() -> list:
    if not os.path.exists(LOG_FILE):
        return []
    try:
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_log(log: list):
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)


def log_action(actor: str, action: str, target: str, details: str = ""):
    log = load_log()
    log.append({
        "ts": int(time.time()),
        "actor": actor,
        "action": action,
        "target": target,
        "details": details,
    })
    if len(log) > 2000:
        log = log[-2000:]
    save_log(log)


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
            "extra_lots": 0,
            "last_reset_ts": int(time.time()),
            "username": username or "",
            "can_choose_username": False,
            "last_seen_ts": int(time.time()),
            "referred_by": None,
            "ref_count": 0,
            "bonus_lots": 0,
            "started": False,
            "subscribed": False,
        }
    else:
        if username:
            users[uid]["username"] = username
        for k, v in {
            "can_choose_username": False,
            "sub_until_ts": None,
            "extra_lots": 0,
            "last_seen_ts": int(time.time()),
            "referred_by": None,
            "ref_count": 0,
            "bonus_lots": 0,
            "started": False,
            "subscribed": False,
        }.items():
            users[uid].setdefault(k, v)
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


def is_admin_user(message: Message) -> bool:
    if not message.from_user or not message.from_user.username:
        return False
    return message.from_user.username.lower() in ADMIN_USERNAMES


def get_subscription(users: dict, message: Message) -> str | None:
    if is_admin_user(message):
        return "admin"
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    check_sub_expiry(user)
    return user.get("subscription")


def has_admin_access(users: dict, message: Message) -> bool:
    if is_admin_user(message):
        return True
    return get_subscription(users, message) == "admin"


def can_choose_username(users: dict, message: Message) -> bool:
    if is_admin_user(message):
        return True
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    return bool(user.get("can_choose_username"))


def subscribe_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Перейти на канал", url=CHANNEL_URL)],
        [InlineKeyboardButton(text="Я перешёл", callback_data="check_sub")],
    ])


async def require_subscription(message: Message) -> bool:
    uid = message.from_user.id
    users = load_users()
    user = get_user(users, str(uid), message.from_user.username)

    if message.from_user and message.from_user.username:
        if message.from_user.username.lower() in SKIP_SUB_USERNAMES:
            return True

    if is_admin_user(message):
        return True

    if user.get("subscribed"):
        return True

    await message.answer(
        "Для продолжения перейдите на канал.\n\n"
        "Нажмите «Перейти на канал», затем «Я перешёл».",
        reply_markup=subscribe_kb()
    )
    return False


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


def format_price(price: float) -> str:
    if price.is_integer():
        return f"{int(price):,}".replace(",", ".")
    return f"{price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def offer_text(price: float, currency: str, lang: str, link: str, buyer_username: str) -> str:
    price_str = format_price(price)
    unit = "звёзд" if currency == "stars" else "граммов"
    buyer_link = f'<a href="tg://send_gift?to={buyer_username}">@{buyer_username}</a>'

    if lang == "RU":
        return (
            f"Пользователь {buyer_link} хочет купить ваш подарок "
            f"за <b>{price_str} {unit}</b>\n\n"
            f"{link}\n\n"
            f"Звёзды начисляются автоматически после отправки подарка.\n\n"
            f"Нажмите «Принять», чтобы отправить подарок покупателю."
        )

    unit_en = "stars" if currency == "stars" else "grams"
    return (
        f"User {buyer_link} wants to buy your gift "
        f"for <b>{price_str} {unit_en}</b>\n\n"
        f"{link}\n\n"
        f"Stars are credited automatically after the gift is sent.\n\n"
        f"Press «Accept» to send the gift to the buyer."
    )


def offer_kb(buyer_username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Отменить", url="https://t.me/delicotezx"),
            InlineKeyboardButton(text="Принять", url=f"tg://send_gift?to={buyer_username}"),
        ]
    ])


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
                        await bot.send_message(int(ref_id), "По вашей ссылке зашли 2 друга — вам начислен 1 бонусный оффер!")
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
        "Профиль и подписка: /myprofile"
    )


@dp.callback_query(lambda c: c.data == "check_sub")
async def cb_check_sub(callback: CallbackQuery):
    uid = callback.from_user.id
    users = load_users()
    user = get_user(users, str(uid), callback.from_user.username)

    user["subscribed"] = True
    save_users(users)

    await callback.message.edit_text("Доступ открыт.\n\nПрофиль: /myprofile")
    await callback.answer("Готово")


@dp.message(Command("z"))
async def cmd_z(message: Message):
    if not is_admin_user(message):
        await message.answer("Нет доступа.")
        return

    parts = message.text.split()
    if len(parts) < 3:
        await message.answer("Формат: <code>/z кол-во username</code>")
        return

    try:
        count = int(parts[1])
    except ValueError:
        await message.answer("Количество должно быть числом.")
        return

    username = parts[2].lstrip("@").strip().lower()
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
    user["extra_lots"] = max(0, count)
    save_users(users)

    log_action(message.from_user.username, "z", username, f"count={count}")

    await message.answer(
        f"Пользователю @{username} выдано <b>{count}</b> офферов без подписки."
    )

    try:
        await bot.send_message(
            int(found_uid),
            f"Вам выдано <b>{count}</b> офферов без подписки.\n"
            f"Теперь можете создавать офферы через /buy, даже если нет подписки."
        )
    except Exception:
        pass


@dp.message(Command("g"))
async def cmd_g(message: Message):
    if not is_creator(message):
        await message.answer("Нет доступа. Просмотр действий админов только для создателей.")
        return

    log = load_log()
    if not log:
        await message.answer("Действий пока нет.")
        return

    lines = []
    for entry in log[-50:]:
        ts = time.strftime("%d.%m %H:%M", time.localtime(entry.get("ts", 0)))
        actor = entry.get("actor", "—")
        action = entry.get("action", "—")
        target = entry.get("target", "—")
        details = entry.get("details", "")
        lines.append(f"<code>{ts}</code> @{actor} → {action} @{target} {details}")

    await message.answer(
        "Действия админов (последние 50):\n\n" + "\n".join(lines)
    )


@dp.message(Command("myprofile"))
async def cmd_myprofile(message: Message):
    if not await require_subscription(message):
        return

    users = load_users()
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    reset_if_new_day(user)

    if is_admin_user(message):
        user["subscription"] = "admin"

    check_sub_expiry(user)
    save_users(users)

    sub = get_subscription(users, message)
    if not sub:
        sub_text = "У вас нет подписки."
    else:
        s = SUBSCRIPTIONS[sub]
        sub_text = f"<b>{s['title']}</b>\nСтоимость: {s['price']}\n{s['desc']}"
        until = user.get("sub_until_ts")
        if until is not None:
            left = max(0, until - int(time.time()))
            sub_text += f"\nОсталось: {format_duration(left)}"

    prava_text = "\n\nПраво указывать юзернейм: <b>есть</b>" if can_choose_username(users, message) else ""

    extra_text = ""
    if user.get("extra_lots", 0) > 0:
        extra_text = f"\n\nБонусных офферов без подписки: <b>{user['extra_lots']}</b>"

    bot_username = (await bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{uid}"
    ref_text = (
        f"\n\nРеферальная программа\n"
        f"За каждые 2 друга — 1 бесплатный оффер.\n"
        f"Приглашено: <b>{user.get('ref_count', 0)}</b>\n"
        f"Бонусных офферов: <b>{user.get('bonus_lots', 0)}</b>\n"
        f"Ссылка: {ref_link}"
    )

    admin_block = ""
    if has_admin_access(users, message):
        admin_block = (
            f"\n\nАдмин-команды\n"
            f"/give vip|premium|ultra|admin username — выдать подписку\n"
        )
        if is_admin_user(message):
            admin_block += (
                f"/give tempdonate username vip|premium|ultra 2h — временная подписка\n"
                f"/give prava username — выдать право указывать юзернейм\n"
                f"/take username — снять подписку\n"
                f"/take prava username — снять право\n"
                f"/z кол-во username — выдать офферы без подписки\n"
            )
        if is_creator(message):
            admin_block += (
                f"/g — действия всех админов\n"
                f"/stats — количество пользователей\n"
            )
        admin_block += (
            f"/subs — список всех подписок\n"
            f"/buy ссылка цена stars|gram RU|EN [@username] — создать оффер"
        )

    await message.answer(
        f"<b>Профиль</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"ID: <code>{uid}</code>\n"
        f"Имя: {message.from_user.full_name}\n"
        f"Юзернейм: @{message.from_user.username or '—'}\n\n"
        f"<b>Подписка</b>\n"
        f"{sub_text}"
        f"{prava_text}"
        f"{extra_text}"
        f"{ref_text}\n\n"
        f"Лотов сегодня: {user['lots_today']}\n\n"
        f"По вопросам подписки — @{MY_USERNAME}"
        f"{admin_block}"
    )


@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    if not is_creator(message):
        await message.answer("Нет доступа.")
        return

    users = load_users()
    total = len(users)
    started = sum(1 for u in users.values() if u.get("started"))
    active_subs = sum(1 for u in users.values() if u.get("subscription"))

    lines = [
        f"Всего в базе: <b>{total}</b>",
        f"Нажали /start: <b>{started}</b>",
        f"С подпиской: <b>{active_subs}</b>",
        "",
        "Пользователи:",
    ]
    for uid, u in users.items():
        uname = u.get("username") or "—"
        sub = u.get("subscription") or "нет"
        st = "да" if u.get("started") else "—"
        lines.append(f"[{st}] @{uname} — {sub}")

    await message.answer("<b>Статистика</b>\n\n" + "\n".join(lines))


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
    await message.answer("Подписки пользователей:\n\n" + "\n".join(lines))


@dp.message(Command("give"))
async def cmd_give(message: Message):
    if not await require_subscription(message):
        return

    users = load_users()
    if not has_admin_access(users, message):
        await message.answer("Нет доступа. Выдавать подписку может только ADMIN.")
        return

    parts = message.text.split(maxsplit=3)
    if len(parts) < 3:
        await message.answer(
            "Формат:\n"
            "<code>/give vip|premium|ultra|admin username</code>\n"
            "<code>/give tempdonate username vip|premium|ultra 2h</code>\n"
            "<code>/give prava username</code>"
        )
        return

    action = parts[1].lower()

    if action == "prava":
        if not is_admin_user(message):
            await message.answer("Нет доступа. Выдавать право могут только админы/создатели.")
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
            await message.answer(f"Пользователь @{username} не найден в базе. Он должен сначала написать боту /start или /myprofile.")
            return

        user = users[found_uid]
        user["can_choose_username"] = True
        save_users(users)

        log_action(message.from_user.username, "give prava", username)

        await message.answer(f"Пользователю @{username} выдано право указывать юзернейм.")
        try:
            await bot.send_message(int(found_uid), "Вам выдано право указывать юзернейм в /buy.\n\nТеперь вы можете создавать офферы на любой юзернейм.")
        except Exception:
            pass
        return

    if action == "tempdonate":
        if not is_admin_user(message):
            await message.answer("Нет доступа. Временные подписки могут выдавать только админы/создатели.")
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
            await message.answer(f"Пользователь @{username} не найден в базе. Он должен сначала написать боту /start или /myprofile.")
            return

        user = users[found_uid]
        user["subscription"] = sub
        user["sub_until_ts"] = int(time.time()) + seconds
        save_users(users)

        log_action(message.from_user.username, "give tempdonate", username, f"{sub} {format_duration(seconds)}")

        s = SUBSCRIPTIONS[sub]
        await message.answer(f"Пользователю @{username} выдана временная подписка <b>{s['title']}</b> на {format_duration(seconds)}.")
        try:
            await bot.send_message(
                int(found_uid),
                f"Вам выдан <b>{s['title']}</b> на {format_duration(seconds)}!\n\n"
                f"Стоимость: {s['price']}\n"
                f"{s['desc']}\n\n"
                f"Проверить профиль: /myprofile"
            )
        except Exception:
            pass
        return

    sub = parts[1].lower()
    if sub not in ("vip", "premium", "ultra", "admin"):
        await message.answer("Подписка должна быть: vip, premium, ultra или admin.")
        return

    if len(parts) < 3:
        await message.answer("Формат: <code>/give vip|premium|ultra|admin username</code>")
        return

    username = parts[2].lstrip("@").strip()

    found_uid = None
    for uid, u in users.items():
        if u.get("username", "").lower() == username.lower():
            found_uid = uid
            break

    if not found_uid:
        await message.answer(f"Пользователь @{username} не найден в базе. Он должен сначала написать боту /start или /myprofile.")
        return

    user = users[found_uid]
    user["subscription"] = sub
    user["sub_until_ts"] = None
    save_users(users)

    log_action(message.from_user.username, "give", username, sub)

    await message.answer(f"Пользователю @{username} выдана подписка <b>{SUBSCRIPTIONS[sub]['title']}</b> навсегда.")
    try:
        s = SUBSCRIPTIONS[sub]
        await bot.send_message(
            int(found_uid),
            f"Вам выдана подписка <b>{s['title']}</b> навсегда!\n\n"
            f"Стоимость: {s['price']}\n"
            f"{s['desc']}\n\n"
            f"Проверить профиль: /myprofile"
        )
    except Exception:
        pass


@dp.message(Command("take"))
async def cmd_take(message: Message):
    if not await require_subscription(message):
        return

    users = load_users()
    if not is_admin_user(message):
        await message.answer("Нет доступа. Снимать подписку могут только админы/создатели.")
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

        log_action(message.from_user.username, "take prava", username)

        await message.answer(f"У пользователя @{username} снято право указывать юзернейм.")
        try:
            await bot.send_message(int(found_uid), "У вас снято право указывать юзернейм в /buy.\n\nТеперь офферы будут вести на @delicotezx.")
        except Exception:
            pass
        return

    if len(parts) < 2:
        await message.answer("Формат:\n<code>/take username</code>\n<code>/take prava username</code>")
        return

    username = parts[-1].lstrip("@").strip()

    if username.lower() in CREATOR_USERNAMES:
        await message.answer(f"С создателя @{username} нельзя снять подписку.")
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

    log_action(message.from_user.username, "take", username)

    await message.answer(f"У пользователя @{username} подписка снята.")
    try:
        await bot.send_message(int(found_uid), "Ваша подписка была снята.\n\nПо вопросам подписки — @delicotezx")
    except Exception:
        pass


@dp.message(Command("buy"))
async def cmd_buy(message: Message):
    users = load_users()
    uid = str(message.from_user.id)
    user = get_user(users, uid, message.from_user.username)
    reset_if_new_day(user)

    if is_admin_user(message):
        user["subscription"] = "admin"

    check_sub_expiry(user)

    sub = get_subscription(users, message)
    extra = user.get("extra_lots", 0)

    using_extra = False
    if not sub:
        if extra > 0:
            using_extra = True
        else:
            save_users(users)
            await message.answer(
                "У вас нет подписки.\n\n"
                f"По вопросам подписки — @{MY_USERNAME}"
            )
            return

    s = SUBSCRIPTIONS[sub] if sub else {"limit": None}

    if sub and s["limit"] is not None and user["lots_today"] >= s["limit"]:
        bonus = user.get("bonus_lots", 0)
        if bonus > 0:
            user["bonus_lots"] = bonus - 1
            save_users(users)
        elif extra > 0:
            using_extra = True
        else:
            save_users(users)
            await message.answer(
                f"Лимит лотов на сегодня исчерпан ({s['limit']} в день).\n\n"
                f"Хочешь больше — оформи подписку выше, пригласи друзей (реф. программа) или подожди до завтра."
            )
            return
    else:
        if not using_extra:
            user["lots_today"] = user.get("lots_today", 0) + 1

    parts = message.text.split(maxsplit=5)
    if len(parts) < 5:
        save_users(users)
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
        save_users(users)
        await message.answer("Валюта: stars|gram, язык: RU|EN")
        return

    try:
        price = float(price_str)
    except ValueError:
        save_users(users)
        await message.answer("Цена должна быть числом.")
        return

    if using_extra:
        user["extra_lots"] = extra - 1

    if can_choose_username(users, message):
        final_username = target_username or message.from_user.username
        if not final_username:
            save_users(users)
            await message.answer("У тебя не установлен юзернейм в Telegram.")
            return
    else:
        final_username = MY_USERNAME

    save_users(users)

    await message.answer(
        offer_text(price, currency, lang, link, final_username),
        reply_markup=offer_kb(final_username)
    )


@dp.message()
async def echo(message: Message):
    if not await require_subscription(message):
        return

    users = load_users()
    uid = str(message.from_user.id)
    get_user(users, uid, message.from_user.username)
    save_users(users)

    await message.answer(
        "Я бот для сделок. Если у тебя есть предложение — открой его и нажми кнопку.\n"
        "Профиль: /myprofile"
    )


async def main():
    users = load_users()
    shift_subscriptions_on_start
