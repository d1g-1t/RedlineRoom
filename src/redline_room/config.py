"""Application settings — names and defaults from TZ § 5.T."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All tunable parameters from § 5.T plus runtime wiring."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    env: str = Field(default="dev", alias="ENV")
    instance_id: str = Field(default="app1", alias="INSTANCE_ID")
    database_url: str = Field(
        default="postgresql+asyncpg://redline:redline-dev-change-me@localhost:55488/redline_room",
        alias="DATABASE_URL",
    )
    allowed_origins: str = Field(
        default="http://localhost:8188,http://127.0.0.1:8188",
        alias="ALLOWED_ORIGINS",
    )

    paseto_public_key: str = Field(default="", alias="PASETO_PUBLIC_KEY")
    paseto_secret_key: str = Field(default="", alias="PASETO_SECRET_KEY")

    parties_min: int = Field(default=2, alias="PARTIES_MIN")
    parties_max: int = Field(default=6, alias="PARTIES_MAX")
    invitation_ttl_max_days: int = Field(default=7, alias="INVITATION_TTL_MAX_DAYS")
    ws_ticket_ttl: int = Field(default=60, alias="WS_TICKET_TTL")
    rest_token_ttl: int = Field(default=900, alias="REST_TOKEN_TTL")
    max_update_bytes: int = Field(default=262_144, alias="MAX_UPDATE_BYTES")
    max_message_bytes: int = Field(default=65_536, alias="MAX_MESSAGE_BYTES")
    max_conn_per_user_room: int = Field(default=5, alias="MAX_CONN_PER_USER_ROOM")
    max_online_per_room: int = Field(default=50, alias="MAX_ONLINE_PER_ROOM")
    updates_rate: float = Field(default=30.0, alias="UPDATES_RATE")
    updates_burst: int = Field(default=60, alias="UPDATES_BURST")
    send_queue_max: int = Field(default=256, alias="SEND_QUEUE_MAX")
    rejects_before_close: int = Field(default=3, alias="REJECTS_BEFORE_CLOSE")
    suggestion_clock_skew: int = Field(default=300, alias="SUGGESTION_CLOCK_SKEW")
    awareness_timeout: int = Field(default=30, alias="AWARENESS_TIMEOUT")
    room_idle_unload: int = Field(default=120, alias="ROOM_IDLE_UNLOAD")
    compaction_interval: int = Field(default=60, alias="COMPACTION_INTERVAL")
    compaction_threshold: int = Field(default=500, alias="COMPACTION_THRESHOLD")
    update_retention: int = Field(default=86_400, alias="UPDATE_RETENTION")
    shutdown_grace: int = Field(default=10, alias="SHUTDOWN_GRACE")
    max_doc_bytes: int = Field(default=8_388_608, alias="MAX_DOC_BYTES")
    import_max_bytes: int = Field(default=5_242_880, alias="IMPORT_MAX_BYTES")
    comment_body_max: int = Field(default=10_000, alias="COMMENT_BODY_MAX")
    comment_quote_max: int = Field(default=500, alias="COMMENT_QUOTE_MAX")

    otel_service_name: str = Field(default="redline-room", alias="OTEL_SERVICE_NAME")
    otel_exporter: str = Field(default="none", alias="OTEL_EXPORTER")

    # Host ports (documentation / Makefile)
    postgres_host_port: int = Field(default=55_488, alias="POSTGRES_HOST_PORT")
    proxy_host_port: int = Field(default=8188, alias="PROXY_HOST_PORT")
    app1_host_port: int = Field(default=8181, alias="APP1_HOST_PORT")
    app2_host_port: int = Field(default=8182, alias="APP2_HOST_PORT")

    @property
    def origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_dev(self) -> bool:
        return self.env.lower() == "dev"

    @property
    def rest_aud(self) -> str:
        return "redline-room-api"


@lru_cache
def get_settings() -> Settings:
    return Settings()
