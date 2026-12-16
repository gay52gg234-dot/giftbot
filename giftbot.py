import asyncio
import os
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.filters import Command
from aiogram.enums import ParseMode

BOT_TOKEN = "9272043830:AAFQXFSVWWU6IAZdavsRDrv_B7840UcDU2I"
MY_USERNAME = "delicotezx"

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN не задан")

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()


def format_price(price: float) -> str:
    if price.is_integer():
        return f"{int(price):,}".replace(",", ".")
    return f"{price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def currency_icon(currency: str) -> str:
    return "⭐" if currency == "stars" else "💎"


def offer_text(price: float, currency: str, lang: str, link: str) -> str:
    price_str = format_price(price)
    icon = currency_icon(currency)
    user_link = f'<a href="tg://send_gift?to={MY_USERNAME}">@{MY_USERNAME}</a>'

    if lang == "RU":
        return (
            f"🎁 <b>Предложение по подарку</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 <b>Покупатель:</b> {user_link}\n"
            f"🔗 <b>Подарок:</b> {link}\n"
            f"💰 <b>Цена:</b> {price_str} {icon}\n\n"
            f"<b>Что нужно сделать</b>\n"
            f"1. Нажми «Отправить подарок» — откроется экран передачи.\n"
            f"2. Отправь подарок покупателю @{MY_USERNAME}.\n"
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
        f"2. Send the gift to the buyer @{MY_USERNAME}.\n"
        f"3. After delivery, payment {price_str} {icon} is credited automatically "
        f"via the connected service.\n\n"
        f"<b>Why this is good for you</b>\n"
        f"• The buyer has already confirmed the deal.\n"
        f"• Payment is sent right after the gift is delivered — no waiting.\n"
        f"• No middlemen, everything directly through Telegram.\n"
        f"• If the gift doesn't arrive, the payment is not charged.\n\n"
        f"👇 Press <b>«Send gift»</b> to complete the deal."
    )


def offer_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="📤 Отправить подарок",
            url=f"tg://send_gift?to={MY_USERNAME}"
        )]
    ])


@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Привет. Это бот для сделок с подарками.\n\n"
        "Здесь всё просто: продавец отправляет подарок покупателю, "
        "покупатель получает его, а оплата начисляется автоматически "
        "через подключённый сервис.\n\n"
        "Бот не хранит подарки и не вмешивается в передачу — "
        "только помогает оформить сделку.\n\n"
        "Если тебе пришло предложение — открой его и нажми кнопку. "
        "Если что-то пошло не так — напиши покупателю."
    )


@dp.message(Command("buy"))
async def cmd_buy(message: Message):
    parts = message.text.split(maxsplit=4)
    if len(parts) < 5:
        await message.answer(
            "Формат: <code>/buy ссылка цена stars|gram RU|EN</code>\n"
            "Пример: <code>/buy https://t.me/nft/SharpTongue-3810 25000 stars RU</code>"
        )
        return

    _, link, price_str, currency, lang = parts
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

    await message.answer(
        offer_text(price, currency, lang, link),
        reply_markup=offer_kb()
    )


@dp.message()
async def echo(message: Message):
    await message.answer(
        "Я бот для сделок. Если у тебя есть предложение — открой его и нажми кнопку.\n"
        "Если что-то пошло не так — напиши покупателю."
    )


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())