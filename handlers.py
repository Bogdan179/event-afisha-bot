import logging
from collections import defaultdict
from datetime import date, timedelta
from html import escape

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, ErrorEvent, Message

from api_client import AfishaApiClient, AfishaApiError
from keyboards import city_keyboard, events_keyboard, main_keyboard
from storage import SettingsStorage

router = Router()
CATEGORY_NAMES = {"all": "кино и театр", "cinema": "кино", "theatre": "театр"}
CITIES = {"москва": "Москва", "санкт-петербург": "Санкт-Петербург"}


class SearchForm(StatesGroup):
    waiting_for_query = State()


def format_events(payload: dict) -> str:
    """Преобразует страницу событий в компактное сообщение."""
    if not payload["items"]:
        return "По выбранным условиям события не найдены. Попробуйте другой день, город или запрос."
    lines = [f'Найдено событий: {payload["total"]}. Показаны {payload["offset"] + 1}–{payload["offset"] + len(payload["items"])}.']
    for index, event in enumerate(payload["items"], start=1):
        sessions = ", ".join(f'{s["date"][8:10]}.{s["date"][5:7]} {s["time"]}' for s in event["sessions"][:4])
        kind = "🎬" if event["category"] == "cinema" else "🎭"
        lines.append(
            f'\n{index}. {kind} <b>{escape(event["title"])}</b>\n'
            f'📍 {escape(event["venue"])}\n🕒 {sessions}\n💰 от {event["price_rub"]} ₽'
        )
    return "\n".join(lines)


def format_event(event: dict) -> str:
    """Формирует подробную карточку события с группировкой сеансов по датам."""
    grouped = defaultdict(list)
    for session in event["sessions"]:
        grouped[session["date"]].append(session["time"])
    schedule = "\n".join(
        f'• {day[8:10]}.{day[5:7]}.{day[:4]}: {", ".join(times)}'
        for day, times in grouped.items()
    )
    kind = "Фильм" if event["category"] == "cinema" else "Спектакль"
    return (
        f'<b>{escape(event["title"])}</b>\n\n{kind} • {escape(event["genre"])}\n'
        f'📍 {escape(event["venue"])}, {escape(event["city"])}\n'
        f'🏠 {escape(event["address"])}\n⏱ {event["duration_minutes"]} мин.\n'
        f'💰 от {event["price_rub"]} ₽\n\n<b>Расписание</b>\n{schedule}\n\n'
        f'{escape(event["description"])}'
    )


async def load_events(api: AfishaApiClient, filters: dict, offset: int = 0) -> dict:
    """Запрашивает страницу афиши с сохранёнными фильтрами."""
    return await api.get_events(**filters, offset=offset, limit=5)


async def send_events(
    message: Message,
    api: AfishaApiClient,
    settings_storage: SettingsStorage,
    state: FSMContext,
    day: str | None = None,
    query: str | None = None,
) -> None:
    """Сохраняет фильтры пользователя и отправляет первую страницу афиши."""
    await state.clear()
    settings = await settings_storage.get(message.from_user.id)
    filters = {"city": settings["city"], "category": settings["category"], "date": day, "q": query}
    await state.update_data(filters=filters)
    try:
        payload = await load_events(api, filters)
    except AfishaApiError as exc:
        await message.answer(f"Не удалось получить афишу: {exc}")
        return
    await message.answer(
        format_events(payload),
        reply_markup=events_keyboard(payload["items"], payload["offset"], payload["total"]) if payload["items"] else None,
    )


@router.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    """Приветствует пользователя и показывает основные команды."""
    await state.clear()
    await message.answer(
        "Здравствуйте! Я показываю расписание фильмов и спектаклей. "
        "Выберите действие кнопкой или просто напишите название события.",
        reply_markup=main_keyboard(),
    )


@router.message(Command("help"))
@router.message(F.text == "ℹ️ Помощь")
async def help_command(message: Message) -> None:
    """Выводит справку по командам и способам ввода."""
    await message.answer(
        "/events [название] — афиша или поиск\n/today — сеансы сегодня\n"
        "/tomorrow — сеансы завтра\n/city [город] — выбрать город\n"
        "/search — поиск по названию, площадке или жанру\n"
        "/settings — текущие настройки\n/cancel — отменить ввод поиска\n/help — справка",
        reply_markup=main_keyboard(),
    )


@router.message(Command("settings"))
@router.message(F.text == "⚙️ Настройки")
async def settings_command(message: Message, settings_storage: SettingsStorage) -> None:
    """Показывает сохранённые город и категорию пользователя."""
    settings = await settings_storage.get(message.from_user.id)
    await message.answer(
        f'Город: {settings["city"]}\nКатегория: {CATEGORY_NAMES.get(settings["category"], "кино и театр")}'
    )


@router.message(Command("city"))
@router.message(F.text == "🏙 Город")
async def choose_city(message: Message, command: CommandObject | None = None, settings_storage: SettingsStorage | None = None) -> None:
    """Предлагает кнопки города или сохраняет город из аргумента команды."""
    if command and command.args:
        city = CITIES.get(command.args.strip().casefold())
        if city is None:
            await message.answer("Доступны города: Москва и Санкт-Петербург.")
            return
        await settings_storage.update(message.from_user.id, city=city)
        await message.answer(f"Город сохранён: {city}")
        return
    await message.answer("Выберите город:", reply_markup=city_keyboard())


@router.callback_query(F.data.startswith("city:"))
async def save_city(callback: CallbackQuery, settings_storage: SettingsStorage) -> None:
    """Сохраняет город, выбранный встроенной кнопкой."""
    city = callback.data.split(":", 1)[1]
    await settings_storage.update(callback.from_user.id, city=city)
    await callback.message.answer(f"Город сохранён: {city}")
    await callback.answer()


@router.message(F.text.in_(["🎬 Кино", "🎭 Театр", "🎟 Вся афиша"]))
async def choose_category(message: Message, api: AfishaApiClient, settings_storage: SettingsStorage, state: FSMContext) -> None:
    """Сохраняет категорию и сразу обновляет афишу."""
    category = {"🎬 Кино": "cinema", "🎭 Театр": "theatre", "🎟 Вся афиша": "all"}[message.text]
    await settings_storage.update(message.from_user.id, category=category)
    await send_events(message, api, settings_storage, state)


@router.message(Command("today"))
@router.message(F.text == "📅 Сегодня")
async def today(message: Message, api: AfishaApiClient, settings_storage: SettingsStorage, state: FSMContext) -> None:
    """Показывает события, у которых есть сеансы сегодня."""
    await send_events(message, api, settings_storage, state, date.today().isoformat())


@router.message(Command("tomorrow"))
@router.message(F.text == "📆 Завтра")
async def tomorrow(message: Message, api: AfishaApiClient, settings_storage: SettingsStorage, state: FSMContext) -> None:
    """Показывает события, у которых есть сеансы завтра."""
    await send_events(message, api, settings_storage, state, (date.today() + timedelta(days=1)).isoformat())


@router.message(Command("events"))
@router.message(F.text == "🗓 Все даты")
async def all_events(
    message: Message,
    api: AfishaApiClient,
    settings_storage: SettingsStorage,
    state: FSMContext,
    command: CommandObject | None = None,
) -> None:
    """Показывает афишу на все даты или выполняет поиск по аргументу."""
    query = command.args.strip() if command and command.args else None
    await send_events(message, api, settings_storage, state, query=query)


@router.message(Command("search"))
@router.message(F.text == "🔎 Поиск")
async def start_search(message: Message, state: FSMContext) -> None:
    """Переводит пользователя в состояние ввода поискового запроса."""
    await state.set_state(SearchForm.waiting_for_query)
    await message.answer("Введите название фильма, спектакля, площадки или жанра. Для отмены используйте /cancel.")


@router.message(Command("cancel"))
async def cancel_search(message: Message, state: FSMContext) -> None:
    """Отменяет текущий ввод и очищает состояние диалога."""
    await state.clear()
    await message.answer("Действие отменено.", reply_markup=main_keyboard())


@router.message(SearchForm.waiting_for_query, F.text)
async def search_query(message: Message, api: AfishaApiClient, settings_storage: SettingsStorage, state: FSMContext) -> None:
    """Выполняет поиск по тексту, введённому после команды поиска."""
    await send_events(message, api, settings_storage, state, query=message.text.strip())


@router.callback_query(F.data.startswith("page:"))
async def change_page(callback: CallbackQuery, api: AfishaApiClient, state: FSMContext) -> None:
    """Загружает и отображает соседнюю страницу результатов."""
    data = await state.get_data()
    filters = data.get("filters")
    if not filters:
        await callback.answer("Срок действия списка истёк. Повторите запрос.", show_alert=True)
        return
    offset = max(0, int(callback.data.split(":", 1)[1]))
    try:
        payload = await load_events(api, filters, offset)
    except AfishaApiError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    await callback.message.edit_text(
        format_events(payload),
        reply_markup=events_keyboard(payload["items"], payload["offset"], payload["total"]),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("event:"))
async def event_details(callback: CallbackQuery, api: AfishaApiClient) -> None:
    """Отправляет подробную карточку выбранного события."""
    try:
        event = await api.get_event(callback.data.split(":", 1)[1])
    except AfishaApiError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    await callback.message.answer(format_event(event))
    await callback.answer()


@router.message(F.text)
async def text_search(message: Message, api: AfishaApiClient, settings_storage: SettingsStorage, state: FSMContext) -> None:
    """Использует произвольный текст как поисковый запрос по афише."""
    if message.text.startswith("/"):
        await message.answer("Неизвестная команда. Используйте /help.")
        return
    await send_events(message, api, settings_storage, state, query=message.text.strip())


@router.errors()
async def handle_error(event: ErrorEvent) -> bool:
    """Логирует непредвиденную ошибку и сообщает пользователю о сбое."""
    logging.error("Ошибка обработки обновления: %s", event.exception)
    if event.update.message:
        await event.update.message.answer("Произошла внутренняя ошибка. Попробуйте повторить запрос позже.")
    return True
