"""Configuration from the environment, validated at the boundary."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class StackSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="STACK_", extra="ignore")

    tape_url: str = "http://localhost:8080"
    ledger_url: str = "http://localhost:8001"
    gatekeeper_url: str = "http://localhost:8002"
    shootout_url: str = "http://localhost:8000"
    beacon_url: str = "http://localhost:3000"
    tempo_url: str | None = "http://localhost:3200"
    trajectories_dir: str = "out/trajectories"
    report_file: str | None = None
    """Where `stack smoke` and `stack tour` also write their report as JSON, if set."""
    context_budget: int = Field(default=2048, gt=0)
    wait_seconds: float = Field(default=60.0, ge=0)

    def base_urls(self) -> dict[str, str]:
        return {
            "tape": self.tape_url,
            "ledger": self.ledger_url,
            "gatekeeper": self.gatekeeper_url,
            "shootout": self.shootout_url,
            "beacon": self.beacon_url,
        }
