"""Runtime settings for the gateway and model calls."""

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PRAMAAN_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        validate_by_name=True,
        validate_by_alias=True,
    )

    api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("CMD_API_KEY", "PRAMAAN_API_KEY"),
    )
    gateway_root: str = "https://api.commandcode.ai/provider"
    timeout_s: float = Field(default=60.0, gt=0)
    max_output_tokens: int = Field(default=2048, gt=0)
    cheap_mode: bool = False
    cheap_model: str = "deepseek/deepseek-v4-flash"

    @property
    def openai_base_url(self) -> str:
        return f"{self.gateway_root.rstrip('/')}/v1"

    @property
    def anthropic_base_url(self) -> str:
        return self.gateway_root.rstrip("/")
