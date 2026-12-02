import asyncio
from typing import Any

import aiohttp


class AfishaApiError(Exception):
    pass


class AfishaApiClient:
    def __init__(self, base_url: str, timeout: float = 10) -> None:
        """Сохраняет адрес REST API и предельное время ожидания."""
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict:
        """Выполняет GET-запрос и преобразует сетевые ошибки в исключение приложения."""
        clean_params = {key: value for key, value in (params or {}).items() if value not in (None, "", "all")}
        try:
            async with asyncio.timeout(self.timeout):
                async with aiohttp.ClientSession() as session:
                    async with session.get(f"{self.base_url}{path}", params=clean_params) as response:
                        payload = await response.json(content_type=None)
                        if response.status >= 400:
                            raise AfishaApiError(payload.get("detail", f"Ошибка API: {response.status}"))
                        return payload
        except (TimeoutError, aiohttp.ClientError, ValueError) as exc:
            raise AfishaApiError("Сервис афиши временно недоступен") from exc

    async def get_events(self, **filters: Any) -> dict:
        """Получает список событий с фильтрами и параметрами страницы."""
        return await self._get("/events", filters)

    async def get_event(self, event_id: str) -> dict:
        """Получает подробные сведения об одном событии."""
        return await self._get(f"/events/{event_id}")
