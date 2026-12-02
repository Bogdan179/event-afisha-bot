import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_API_URL = "http://127.0.0.1:8080/api/v1"
DEFAULT_SETTINGS_FILE = Path("user_settings.json")


@dataclass(frozen=True, slots=True)
class Config:
    bot_token: str
    api_url: str = DEFAULT_API_URL
    settings_file: Path = DEFAULT_SETTINGS_FILE

    @classmethod
    def from_env(cls) -> "Config":
        """Читает конфигурацию приложения из переменных окружения."""
        token = os.getenv("BOT_TOKEN", "").strip()
        if not token:
            raise RuntimeError("Не задана переменная окружения BOT_TOKEN")
        return cls(
            bot_token=token,
            api_url=os.getenv("API_URL", DEFAULT_API_URL).rstrip("/"),
            settings_file=Path(os.getenv("SETTINGS_FILE", str(DEFAULT_SETTINGS_FILE))),
        )
