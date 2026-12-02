import logging
import os
from datetime import date

from aiohttp import web

from schedule_data import get_schedule


class ScheduleService:
    def __init__(self) -> None:
        """Загружает расписание в память REST API."""
        self.events = get_schedule()

    def find(self, city: str | None, category: str | None, day: str | None, query: str | None) -> list[dict]:
        """Фильтрует события по городу, категории, дате и поисковой строке."""
        if day:
            try:
                date.fromisoformat(day)
            except ValueError as exc:
                raise ValueError("Дата должна иметь формат ГГГГ-ММ-ДД") from exc
        if category and category not in {"cinema", "theatre"}:
            raise ValueError("Категория должна быть cinema или theatre")
        result = self.events
        if city:
            result = [event for event in result if event["city"].casefold() == city.casefold()]
        if category:
            result = [event for event in result if event["category"] == category]
        if day:
            result = [event for event in result if any(s["date"] == day for s in event["sessions"])]
        if query:
            needle = query.casefold()
            result = [
                event for event in result
                if needle in f'{event["title"]} {event["venue"]} {event["genre"]}'.casefold()
            ]
        return result

    def get(self, event_id: str) -> dict | None:
        """Находит одно событие по его идентификатору."""
        return next((event for event in self.events if event["id"] == event_id), None)


async def health(request: web.Request) -> web.Response:
    """Возвращает признак работоспособности REST API."""
    return web.json_response({"status": "ok"})


async def list_events(request: web.Request) -> web.Response:
    """Возвращает страницу событий с учётом параметров фильтрации."""
    try:
        offset = max(0, int(request.query.get("offset", 0)))
        limit = min(50, max(1, int(request.query.get("limit", 10))))
        items = request.app["service"].find(
            city=request.query.get("city"),
            category=request.query.get("category"),
            day=request.query.get("date"),
            query=request.query.get("q"),
        )
    except ValueError as exc:
        return web.json_response({"detail": str(exc)}, status=400)
    return web.json_response({
        "total": len(items),
        "offset": offset,
        "limit": limit,
        "items": items[offset:offset + limit],
    })


async def get_event(request: web.Request) -> web.Response:
    """Возвращает подробную карточку события или ошибку 404."""
    event = request.app["service"].get(request.match_info["event_id"])
    if event is None:
        return web.json_response({"detail": "Событие не найдено"}, status=404)
    return web.json_response(event)


def create_app() -> web.Application:
    """Создаёт приложение REST API и регистрирует маршруты."""
    app = web.Application()
    app["service"] = ScheduleService()
    app.router.add_get("/health", health)
    app.router.add_get("/api/v1/events", list_events)
    app.router.add_get("/api/v1/events/{event_id}", get_event)
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    web.run_app(
        create_app(),
        host=os.getenv("API_HOST", "127.0.0.1"),
        port=int(os.getenv("API_PORT", "8080")),
    )
