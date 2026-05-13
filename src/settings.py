import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv


@dataclass(frozen=True)
class BrightDataProxy:
    host: str
    port: int
    username: str
    password: str

    @property
    def server(self) -> str:
        return f"http://{self.host}:{self.port}"


@dataclass(frozen=True)
class Settings:
    country: str
    config: dict
    brightdata: BrightDataProxy | None


def load_settings(config_path: str | Path = "config.yaml") -> Settings:
    load_dotenv()

    path = Path(config_path)
    config = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}

    proxy = None
    required = ("BRD_HOST", "BRD_PORT", "BRD_USER", "BRD_PASS")
    proxy_disabled = os.getenv("DISABLE_BRIGHTDATA_PROXY", "").lower() in {"1", "true", "yes"}
    if not proxy_disabled and all(os.getenv(name) for name in required):
        proxy = BrightDataProxy(
            host=os.environ["BRD_HOST"],
            port=int(os.environ["BRD_PORT"]),
            username=os.environ["BRD_USER"],
            password=os.environ["BRD_PASS"],
        )

    return Settings(
        country=str(config.get("country", "CI")).upper(),
        config=config,
        brightdata=proxy,
    )
