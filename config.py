import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Config:
    bot_token: str
    api_url: str = "http://127.0.0.1:8080/api/v1"
    settings_file: Path = Path("user_settings.json")

    @classmethod
    def from_env(cls) -> "Config":
        """Читает конфигурацию приложения из переменных окружения."""
        token = os.getenv("BOT_TOKEN", "").strip()
        if not token:
            raise RuntimeError("Не задана переменная окружения BOT_TOKEN")
        return cls(
            bot_token=token,
            api_url=os.getenv("API_URL", cls.api_url).rstrip("/"),
            settings_file=Path(os.getenv("SETTINGS_FILE", str(cls.settings_file))),
        )
