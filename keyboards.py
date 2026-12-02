from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup


MAIN_BUTTONS = ("🎬 Кино", "🎭 Театр", "🎟 Вся афиша", "📅 Сегодня", "📆 Завтра", "🗓 Все даты", "🏙 Город", "🔎 Поиск", "⚙️ Настройки", "ℹ️ Помощь")


def main_keyboard() -> ReplyKeyboardMarkup:
    """Создаёт основную клавиатуру команд бота."""
    rows = [
        [KeyboardButton(text="🎬 Кино"), KeyboardButton(text="🎭 Театр")],
        [KeyboardButton(text="🎟 Вся афиша"), KeyboardButton(text="🔎 Поиск")],
        [KeyboardButton(text="📅 Сегодня"), KeyboardButton(text="📆 Завтра"), KeyboardButton(text="🗓 Все даты")],
        [KeyboardButton(text="🏙 Город"), KeyboardButton(text="⚙️ Настройки"), KeyboardButton(text="ℹ️ Помощь")],
    ]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def city_keyboard() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру выбора доступного города."""
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Москва", callback_data="city:Москва"),
        InlineKeyboardButton(text="Санкт-Петербург", callback_data="city:Санкт-Петербург"),
    ]])


def events_keyboard(items: list[dict], offset: int, total: int) -> InlineKeyboardMarkup:
    """Создаёт кнопки карточек событий и перехода между страницами."""
    rows = [[InlineKeyboardButton(text=f"Подробнее: {index + 1}", callback_data=f'event:{item["id"]}')]
            for index, item in enumerate(items)]
    navigation = []
    if offset > 0:
        navigation.append(InlineKeyboardButton(text="← Назад", callback_data=f"page:{max(0, offset - 5)}"))
    if offset + len(items) < total:
        navigation.append(InlineKeyboardButton(text="Вперёд →", callback_data=f"page:{offset + 5}"))
    if navigation:
        rows.append(navigation)
    return InlineKeyboardMarkup(inline_keyboard=rows)
