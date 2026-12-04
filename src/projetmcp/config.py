import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

from projetmcp.errors import ConfigurationError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"
DEFAULT_AUTH_LOG_PATH = Path("auth_test.log")
SETTINGS_ENV_VARS = (
    "MODEL_PROVIDER",
    "MODEL_NAME",
    "MODEL_API_URL",
    "MODEL_TIMEOUT",
    "OLLAMA_URL",
    "OLLAMA_MODEL",
    "OLLAMA_TIMEOUT",
    "AUTH_LOG_PATH",
    "AGENT_BRUTE_FORCE_THRESHOLD",
    "LOG_SUMMARY_BRUTE_FORCE_THRESHOLD",
    "LOG_LEVEL",
)


@dataclass(frozen=True)
class Settings:
    model_provider: str
    model_name: str
    model_api_key: str
    model_api_url: str
    model_timeout: float
    auth_log_path: Path
    agent_brute_force_threshold: int
    log_summary_brute_force_threshold: int
    log_level: str

    @property
    def ollama_url(self) -> str:
        return self.model_api_url

    @property
    def ollama_model(self) -> str:
        return self.model_name

    @property
    def ollama_timeout(self) -> float:
        return self.model_timeout

    @classmethod
    def from_mapping(cls, environment: Mapping[str, str]) -> "Settings":
        """Create validated settings from environment-style key/value pairs."""
        model_provider = environment.get("MODEL_PROVIDER", "ollama").strip().lower()
        if model_provider not in {"ollama", "gemini", "mistral"}:
            raise ConfigurationError(
                "MODEL_PROVIDER must be one of: ollama, gemini, mistral."
            )

        model_defaults = {
            "ollama": (
                "mistral",
                "http://localhost:11434/api/chat",
            ),
            "gemini": (
                "gemini-3.5-flash-lite",
                "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            ),
            "mistral": (
                "mistral-small-latest",
                "https://api.mistral.ai/v1/chat/completions",
            ),
        }
        default_model, default_url = model_defaults[model_provider]
        provider_env_prefix = model_provider.upper()
        legacy_model_key = f"{provider_env_prefix}_MODEL"
        model_name = environment.get(
            "MODEL_NAME", environment.get(legacy_model_key, default_model)
        ).strip()
        if not model_name:
            raise ConfigurationError("MODEL_NAME cannot be empty.")

        legacy_url_key = (
            "OLLAMA_URL" if model_provider == "ollama" else "MODEL_API_URL"
        )
        model_api_url = environment.get(
            "MODEL_API_URL", environment.get(legacy_url_key, default_url)
        ).strip()
        parsed_url = urlsplit(model_api_url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise ConfigurationError("MODEL_API_URL must be an absolute HTTP(S) URL.")

        provider_api_key = environment.get(
            f"{provider_env_prefix}_API_KEY", ""
        ).strip()
        model_api_key = (
            environment.get("MODEL_API_KEY", "").strip() or provider_api_key
        )

        timeout_name = (
            "MODEL_TIMEOUT"
            if "MODEL_TIMEOUT" in environment or model_provider != "ollama"
            else "OLLAMA_TIMEOUT"
        )
        timeout = _positive_float(environment, timeout_name, 120.0)
        agent_threshold = _positive_int(
            environment, "AGENT_BRUTE_FORCE_THRESHOLD", 3
        )
        summary_threshold = _positive_int(
            environment, "LOG_SUMMARY_BRUTE_FORCE_THRESHOLD", 5
        )

        auth_log_value = environment.get(
            "AUTH_LOG_PATH", str(DEFAULT_AUTH_LOG_PATH)
        ).strip()
        if not auth_log_value:
            raise ConfigurationError("AUTH_LOG_PATH cannot be empty.")

        log_level = environment.get("LOG_LEVEL", "INFO").strip().upper()
        if not isinstance(logging.getLevelName(log_level), int):
            raise ConfigurationError(
                "LOG_LEVEL must be a standard Python logging level."
            )

        return cls(
            model_provider=model_provider,
            model_name=model_name,
            model_api_key=model_api_key,
            model_api_url=model_api_url,
            model_timeout=timeout,
            auth_log_path=Path(auth_log_value).expanduser(),
            agent_brute_force_threshold=agent_threshold,
            log_summary_brute_force_threshold=summary_threshold,
            log_level=log_level,
        )


def _positive_float(
    environment: Mapping[str, str], name: str, default: float
) -> float:
    raw_value = environment.get(name)
    if raw_value is None:
        return default
    try:
        value = float(raw_value)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a positive number.") from exc
    if value <= 0:
        raise ConfigurationError(f"{name} must be a positive number.")
    return value


def _positive_int(
    environment: Mapping[str, str], name: str, default: int
) -> int:
    raw_value = environment.get(name)
    if raw_value is None:
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a positive integer.") from exc
    if value < 1:
        raise ConfigurationError(f"{name} must be a positive integer.")
    return value


def load_settings() -> Settings:
    """Load project-level ``.env`` values without overriding the process env."""
    load_dotenv(dotenv_path=ENV_FILE, override=False)
    return Settings.from_mapping(os.environ)
