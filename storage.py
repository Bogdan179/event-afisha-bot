import asyncio
import json
from pathlib import Path
from typing import Any


class SettingsStorage:
    DEFAULTS = {"city": "Москва", "category": "all"}

    def __init__(self, path: Path) -> None:
        """Задаёт путь к JSON-файлу пользовательских настроек."""
        self.path = path
        self.lock = asyncio.Lock()

    def _read(self) -> dict[str, dict[str, Any]]:
        """Читает настройки из файла или возвращает пустой словарь."""
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    async def get(self, user_id: int) -> dict[str, Any]:
        """Возвращает настройки пользователя вместе со значениями по умолчанию."""
        async with self.lock:
            saved = self._read().get(str(user_id), {})
            return {**self.DEFAULTS, **saved}

    async def update(self, user_id: int, **values: Any) -> dict[str, Any]:
        """Обновляет выбранные настройки и атомарно сохраняет JSON-файл."""
        async with self.lock:
            data = self._read()
            current = {**self.DEFAULTS, **data.get(str(user_id), {}), **values}
            data[str(user_id)] = current
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(self.path.suffix + ".tmp")
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(self.path)
            return current
