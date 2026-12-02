from datetime import date, timedelta
from html import escape

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from api_client import AfishaApiClient, AfishaApiError
from keyboards import MAIN_BUTTONS, main_keyboard
from storage import SettingsStorage

router = Router()
CATEGORY_NAMES = {"all": "кино и театр", "cinema": "кино", "theatre": "театр"}


def format_events(payload: dict) -> str:
    """Преобразует страницу событий в компактное сообщение."""
    if not payload["items"]:
        return "По выбранным условиям события не найдены. Попробуйте другой день или категорию."
    lines = [f'Найдено событий: {payload["total"]}']
    for index, event in enumerate(payload["items"], start=payload["offset"] + 1):
        sessions = ", ".join(f'{s["date"][8:10]}.{s["date"][5:7]} {s["time"]}' for s in event["sessions"][:4])
        kind = "🎬" if event["category"] == "cinema" else "🎭"
        lines.append(f'\n{index}. {kind} <b>{escape(event["title"])}</b>\n📍 {escape(event["venue"])}\n🕒 {sessions}\n💰 от {event["price_rub"]} ₽')
    return "\n".join(lines)


async def send_events(message: Message, api: AfishaApiClient, storage: SettingsStorage, day: str | None = None) -> None:
    """Загружает события по настройкам пользователя и отправляет список."""
    settings = await storage.get(message.from_user.id)
    try:
        payload = await api.get_events(city=settings["city"], category=settings["category"], date=day, limit=5)
    except AfishaApiError as exc:
        await message.answer(f"Не удалось получить афишу: {exc}")
        return
    await message.answer(format_events(payload))


@router.message(CommandStart())
async def start(message: Message) -> None:
    """Приветствует пользователя и показывает основные команды."""
    await message.answer("Здравствуйте! Я показываю расписание фильмов и спектаклей. Выберите действие или введите /help.", reply_markup=main_keyboard())


@router.message(Command("help"))
@router.message(F.text == "ℹ️ Помощь")
async def help_command(message: Message) -> None:
    """Выводит справку по командам и способам ввода."""
    await message.answer("/events — вся афиша\n/today — сеансы сегодня\n/tomorrow — сеансы завтра\n/city — выбрать город\n/settings — текущие настройки\n/help — справка", reply_markup=main_keyboard())


@router.message(Command("settings"))
@router.message(F.text == "⚙️ Настройки")
async def settings_command(message: Message, storage: SettingsStorage) -> None:
    """Показывает сохранённые город и категорию пользователя."""
    settings = await storage.get(message.from_user.id)
    await message.answer(f'Город: {settings["city"]}\nКатегория: {CATEGORY_NAMES[settings["category"]]}')


@router.message(F.text.in_(["🎬 Кино", "🎭 Театр", "🎟 Вся афиша"]))
async def choose_category(message: Message, api: AfishaApiClient, storage: SettingsStorage) -> None:
    """Сохраняет категорию и сразу обновляет афишу."""
    category = {"🎬 Кино": "cinema", "🎭 Театр": "theatre", "🎟 Вся афиша": "all"}[message.text]
    await storage.update(message.from_user.id, category=category)
    await send_events(message, api, storage)


@router.message(Command("today"))
@router.message(F.text == "📅 Сегодня")
async def today(message: Message, api: AfishaApiClient, storage: SettingsStorage) -> None:
    """Показывает события, у которых есть сеансы сегодня."""
    await send_events(message, api, storage, date.today().isoformat())


@router.message(Command("tomorrow"))
@router.message(F.text == "📆 Завтра")
async def tomorrow(message: Message, api: AfishaApiClient, storage: SettingsStorage) -> None:
    """Показывает события, у которых есть сеансы завтра."""
    await send_events(message, api, storage, (date.today() + timedelta(days=1)).isoformat())


@router.message(Command("events"))
@router.message(F.text == "🗓 Все даты")
async def all_events(message: Message, api: AfishaApiClient, storage: SettingsStorage) -> None:
    """Показывает афишу на все доступные даты."""
    await send_events(message, api, storage)


@router.message(F.text)
async def unknown_text(message: Message) -> None:
    """Подсказывает доступные команды при неизвестном текстовом вводе."""
    if message.text not in MAIN_BUTTONS:
        await message.answer("Не понял запрос. Используйте кнопки меню или команду /help.")
